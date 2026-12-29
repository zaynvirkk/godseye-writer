"""The council's way out to models: `ask(model, prompt) -> text` over pool keys. Model names are "nim:<id>" (NVIDIA,
OpenAI-style chat, streamed: long answers outlast the gateway's timeout otherwise), "gemini:<id>", "cloudflare:<id>"
(Workers AI, the id without its "@cf/"), "groq:<id>", "requesty:<id>" or "openrouter:<id>:free". A busy model
(an NVIDIA 429 or a Gemini per-minute 429) is tried on the next key; NVIDIA 503/504 or a stream silent for
NIM_SILENCE_S is the model saturated for everyone, so the round ends there; and
when every key is busy the call waits and tries the round again, up to `rounds` times (BUSY_ROUNDS unless the caller
has another model to hand the work to: then 1). A per-day quota is per
model (12-18: Gemini 4 Hydrogen ran out on every key while Gemini Flash had room), so it retires that model on that key
for the job; a key is spent only when every model the job tried on it is. A job starts with the few keys it needs; when every key it
holds is busy, spent or refused it takes more of the pool's (`more`) and goes on with them at once. Once the pool has none
to give it is not asked again for MORE_EVERY_S. When every key fails the call raises and the council treats that model as absent. A model that ends a call
busy rests for every caller in the process, not just the one that heard it, for longer each time it is still busy; when
the rest ends one caller tries it while the others wait on that answer. Google's 5xx is only that call's bad luck, and rests nothing."""
from __future__ import annotations

import base64
import json
import re
import threading
import time
import urllib.error
import urllib.request

NIM = "https://integrate.api.nvidia.com/v1/chat/completions"
GEMINI = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
WORKERS_AI = "https://api.cloudflare.com/client/v4/accounts/{}/ai/run/@cf/{}"
CHAT = {"groq": "https://api.groq.com/openai/v1/chat/completions",
        "requesty": "https://router.requesty.ai/v1/chat/completions",
        "openrouter": "https://openrouter.ai/api/v1/chat/completions"}


# Calls in flight at once per provider, across every job in the process. A call waits for a slot instead of going out
# into a crowd (12-19: 240 pitches went out at once, about 1,600 attempts for 20-60 answers a trial, nearly all of them
# 429s, silences and our own full slots). Groq's free tier is about 8,000 tokens a minute per account and a pitch about
# 5,000; NVIDIA's trial keys 40 a minute each. Requesty takes one call at a time per account (12-25: two at once on
# each of the pool's four keys answered four, eight on one key answered one, the rest "reached its limit of concurrent
# requests"), and the pool holds four.
AT_ONCE = {"nim": 6, "gemini": 8, "groq": 2, "requesty": 4, "cloudflare": 4, "openrouter": 2}
_gates = {p: threading.Semaphore(n) for p, n in AT_ONCE.items()}
BUSY_ROUNDS = 4
BUSY_WAIT_S = 20.0
NIM_SILENCE_S = 120.0  # an NVIDIA stream that says nothing this long is queued behind everyone else: busy (12-19: calls hung 15 minutes)
MORE_EVERY_S = 30.0
INSTANT = ":instant"  # a NIM model named with this ending answers without thinking first (12-23: Nemotron Ultra took 92-180s
# to think before one sentence, 8s without, and long trial calls ran past the writer's limit)
MEDIUM = ":medium"  # one named with this ending thinks in NVIDIA's shorter mode, reasoning_effort "medium" (12-29: thinking in
# full on Fluenetic's pitches, Nemotron spent all 24,000 tokens thinking, 17 minutes a call, and answered 3 of 18 with nothing
# written; NVIDIA: a budget cut leaves the answer empty, so the effort is what to set)
REST_MAX_S = 300.0  # the longest a busy model rests before someone tries it again

# 12-21: four trials' pitches each asked Kimi on their own and got about 3,000 answers of 429 or silence in 90 minutes;
# the flood was itself what kept it busy. Now the first busy answer rests the model for everyone.
_rest: dict[str, float] = {}  # model -> when it may be tried again
_strikes: dict[str, int] = {}  # model -> busy answers in a row
_rest_lock = threading.Lock()


def lab(model: str) -> str:
    """Models from one lab share instincts, so a judge never comes from the draft's own lab."""
    provider, name = model.split(":", 1)
    return name.split("/")[0] if "/" in name else {"gemini": "google"}.get(provider, provider)


class Spent(RuntimeError):
    """A key's daily quota is gone (a Gemini 429 naming a per-day quota)."""


class Denied(RuntimeError):
    """The provider refuses the key itself (401 or 403): trying it again cannot help, so its account is put on hold."""


class Busy(RuntimeError):
    """The model is saturated or a per-minute limit hit: worth trying again after `wait` seconds."""

    def __init__(self, msg: str, wait: float = 0.0, wide: bool = False):
        super().__init__(msg)
        self.wait, self.wide = wait, wide  # wide: the model is saturated for everyone, so the job's other keys won't help


class Full(Busy):
    """Every slot this process allows the provider is in use: our own crowd, so the model itself does not rest."""


class Unlucky(Busy):
    """Google turned this one call away (its 5xx); the next may well be answered, so the model itself does not rest.
    12-25: Gemma answered 25 of 66 calls while each refusal rested it for everyone, up to five minutes at a time."""


def _turn(model: str, wait: bool, by: float = float("inf")) -> None:
    """Waits out a model's rest, or (a caller with another model to hand the work to, or one whose rest would outlast its
    deadline `by`) says it is resting. The first caller after a rest goes as its probe and holds the others off until it
    hears back."""
    while True:
        with _rest_lock:
            now = time.monotonic()
            until = _rest.get(model, 0.0)
            if now >= until:
                if model in _strikes:
                    _rest[model] = now + NIM_SILENCE_S
                return
        if not wait or until > by:
            raise Busy(f"{model}: resting {until - now:.0f}s", wait=until - now, wide=True)
        time.sleep(until - now)


def _rested(model: str, busy: Busy | None) -> None:
    """An answer ends the model's rest; a busy one doubles it."""
    with _rest_lock:
        if busy is None:
            _rest.pop(model, None)
            _strikes.pop(model, None)
            return
        n = _strikes[model] = _strikes.get(model, 0) + 1
        _rest[model] = time.monotonic() + min(REST_MAX_S, max(busy.wait, BUSY_WAIT_S * 2 ** (n - 1)))


def _nim_error(e: urllib.error.HTTPError, model: str) -> Exception:
    """NVIDIA's 429 is the key's rate, 503/504 the model's; a function it marks DEGRADED is down for everyone for a while
    (12-21: its embedder answered 400 DEGRADED to every call for two days and failed every trial)."""
    text = e.read().decode(errors="replace")
    if "DEGRADED" in text:
        return Busy(f"nim {model}: degraded", wide=True)
    if e.code in (429, 503, 504):
        return Busy(f"nim {model}: {e.code}", wide=e.code != 429)
    return RuntimeError(f"nim {model}: {e.code} {text[:200]}")


def _nim(key: str, model: str, prompt: str, timeout: float, temperature: float = 0.9) -> str:
    instant, medium = model.endswith(INSTANT), model.endswith(MEDIUM)
    body = {"model": model.removesuffix(INSTANT).removesuffix(MEDIUM), "messages": [{"role": "user", "content": prompt}], "temperature": temperature, "max_tokens": 24000, "stream": True,
            **({"chat_template_kwargs": {"enable_thinking": False}} if instant else {}), **({"reasoning_effort": "medium"} if medium else {})}
    req = urllib.request.Request(NIM, json.dumps(body).encode(), {"authorization": f"Bearer {key}", "content-type": "application/json"})
    parts = []
    try:
        with urllib.request.urlopen(req, timeout=min(timeout, NIM_SILENCE_S)) as resp:
            for raw in resp:
                line = raw.decode().strip()
                if not line.startswith("data:") or line.endswith("[DONE]"):
                    continue
                ch = json.loads(line[5:]).get("choices") or [{}]
                parts.append((ch[0].get("delta") or {}).get("content") or "")
    except urllib.error.HTTPError as e:
        raise _nim_error(e, model) from e
    except (TimeoutError, urllib.error.URLError) as e:
        if isinstance(e, TimeoutError) or isinstance(getattr(e, "reason", None), TimeoutError):
            raise Busy(f"nim {model}: silent {NIM_SILENCE_S:.0f}s", wide=True) from e
        raise
    return "".join(parts)


def _gemini(key: str, model: str, prompt: str, timeout: float, temperature: float = 1.0, images: tuple = (), thinking: str | None = None) -> str:
    seen = [{"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(i).decode()}} for i in images]
    d = _gemini_post(key, model, GEMINI.format(model), {"contents": [{"parts": [{"text": prompt}, *seen]}], "generationConfig": {"temperature": temperature, **({"thinkingConfig": {"thinkingLevel": thinking}} if thinking else {})}}, timeout)
    return "".join(p.get("text", "") for p in d["candidates"][0].get("content", {}).get("parts", []) if not p.get("thought"))


def _gemini_post(key: str, model: str, url: str, body: dict, timeout: float) -> dict:
    req = urllib.request.Request(url, json.dumps(body).encode(), {"x-goog-api-key": key, "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code == 429:
            body = e.read().decode(errors="replace")
            if re.search(r'"quota_limit_value":\s*"0"', body):  # Google has shut the project off: no reset brings it back (12-25: 10 of 25 keys)
                raise Denied(f"gemini {model}: the project's quota is 0") from e
            if "PerDay" in body:
                raise Spent(f"gemini {model}: quota") from e
            delay = re.search(r'"retryDelay":\s*"([\d.]+)s"', body)
            raise Busy(f"gemini {model}: busy", float(delay.group(1)) if delay else 0.0) from e
        if e.code in (500, 503, 504):
            raise Unlucky(f"gemini {model}: {e.code}", wide=True) from e
        if e.code in (401, 403):
            raise Denied(f"gemini {model}: {e.code}") from e
        raise
    except TimeoutError as e:  # 12-26: with Google crowded, calls hung until they were cut off; another try often gets through
        raise Unlucky(f"gemini {model}: silent {timeout:.0f}s") from e
    return d


def _cloudflare_post(key: str, model: str, body: dict, timeout: float) -> dict:
    """Workers AI; a pool key is "<account id>:<token>". Error 4006 is the account's free neurons for the day running out."""
    account, token = key.split(":", 1)
    req = urllib.request.Request(WORKERS_AI.format(account, model), json.dumps(body).encode(), {"authorization": f"Bearer {token}", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read()).get("result") or {}
    except urllib.error.HTTPError as e:
        text = e.read().decode(errors="replace")
        if "4006" in text or "daily free allocation" in text:
            raise Spent(f"cloudflare {model}: quota") from e
        if e.code in (429, 500, 502, 503, 504):
            raise Busy(f"cloudflare {model}: {e.code}") from e
        raise RuntimeError(f"cloudflare {model}: {e.code} {text[:200]}") from e


def _cloudflare(key: str, model: str, prompt: str, timeout: float, temperature: float = 0.9) -> str:
    res = _cloudflare_post(key, model, {"messages": [{"role": "user", "content": prompt}], "temperature": temperature, "max_tokens": 8000}, timeout)
    answer = res.get("response")
    if isinstance(answer, str):
        return answer
    if answer is not None:  # Workers AI hands back JSON it could parse as an object
        return json.dumps(answer)
    if res.get("choices"):
        return (res["choices"][0].get("message") or {}).get("content") or ""
    return "".join(c.get("text", "") for o in res.get("output") or [] if o.get("type") == "message" for c in o.get("content") or [])



def _chat(provider: str):
    """Groq, Requesty and OpenRouter: plain OpenAI-style chat. A 429 that names a daily or monthly allowance retires the key
    for the job; any other 429, or an upstream that is down, is busy; anything else says what the provider answered.
    The user agent is named: Groq's Cloudflare refuses Python's default one (error 1010)."""
    def call(key: str, model: str, prompt: str, timeout: float, temperature: float = 0.9) -> str:
        if provider == "openrouter" and not model.endswith(":free"):  # the same model without this ending costs money
            raise RuntimeError(f"openrouter {model}: only :free models")
        body = {"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": temperature}
        req = urllib.request.Request(CHAT[provider], json.dumps(body).encode(), {"authorization": f"Bearer {key}", "content-type": "application/json",
                                                                                       "user-agent": "godseye-runner/1"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                d = json.loads(r.read())
        except urllib.error.HTTPError as e:
            text = e.read().decode(errors="replace")
            if e.code == 429 and re.search(r"per day|per-day|daily|requests per day|\bRPD\b|\bTPD\b|monthly|per month", text, re.I):
                raise Spent(f"{provider} {model}: quota") from e
            if e.code in (429, 500, 502, 503, 504):  # what it said goes along (12-25: Requesty refused Gemma for three hours, unread)
                raise Busy(f"{provider} {model}: {e.code} {' '.join(text.split())[:160]}") from e
            raise RuntimeError(f"{provider} {model}: {e.code} {text[:200]}") from e
        return (d["choices"][0].get("message") or {}).get("content") or ""
    return call


_groq, _requesty, _openrouter = _chat("groq"), _chat("requesty"), _chat("openrouter")


class Models:
    """Keys by provider; counts every call per key so the runner can settle the pool's ledger."""

    def __init__(self, keys: dict[str, list[str]], timeout: float = 900, more=None, embed=None):
        self.keys, self.timeout, self.used, self.more, self._embed = keys, timeout, {}, more, embed
        self.asked: dict[str, float] = {}
        self.lock = threading.Lock()
        self.asking = threading.Lock()
        self.turn = 0
        self.out: dict[str, set[str]] = {}  # key -> the models whose quota on it ran out
        self.tried: dict[str, set[str]] = {}
        self.attempted: set[str] = set()
        self.denied: set[str] = set()  # keys their provider refuses outright
        self.stats: dict[str, dict[str, int]] = {}

    def __call__(self, model: str, prompt: str, rounds: int = BUSY_ROUNDS, until: float = float("inf"), **how) -> str:
        """`until`: the monotonic time after which the call stops waiting, for a slot or out a busy model, and raises
        Busy (12-26: forty pitches queued for Gemini's eight slots and drafting ran 184 minutes of its 80). `how`: a
        temperature, a timeout for each attempt, and for Gemini the pictures (JPEG bytes) the prompt talks about and how long
        it may think ("low")."""
        timeout = how.pop("timeout", self.timeout)
        provider, name = model.split(":", 1)
        fn = {"nim": _nim, "gemini": _gemini, "cloudflare": _cloudflare, "groq": _groq, "requesty": _requesty, "openrouter": _openrouter}[provider]
        return self._try(model, lambda key: fn(key, name, prompt, timeout, **how), rounds, until)

    def embed(self, texts: list[str]) -> list[list[float]]:
        """One vector per text, from the embedder the job was given (GodsEye's own, POST /runner/embed)."""
        if not self._embed:
            raise RuntimeError("no embedder for this job")
        return self._embed(texts)

    def _try(self, model: str, call, rounds: int = BUSY_ROUNDS, until: float = float("inf")):
        provider = model.split(":", 1)[0]
        keys = self.keys.setdefault(provider, [])
        if not keys and not self.top_up(provider, 0):
            raise RuntimeError(f"no {provider} key with room today: quota")   # the pool lent none: every key is spent, so a patient caller waits
        _turn(model, wait=rounds > 1, by=until)
        gate = _gates[provider]
        # a caller with another model to hand to (rounds 1) never queues for a slot (12-19: 160 drafts waited on
        # Requesty's two while Gemini Flash sat free); one with nobody else waits its turn
        wait = None if until == float("inf") else max(0.0, until - time.monotonic())
        if not (gate.acquire(timeout=wait) if rounds > 1 else gate.acquire(blocking=False)):
            raise Full(f"{model}: every slot in use", wide=True)
        try:
            return self._keys(model, provider, keys, call, rounds, until)
        finally:
            gate.release()

    def _keys(self, model: str, provider: str, keys: list[str], call, rounds: int, until: float = float("inf")):
        with self.lock:
            self.turn += 1
            start = self.turn
        last: Exception | None = None
        round_ = 0
        while True:
            wait, held = 0.0, len(keys)
            for i in range(held):
                key = keys[(start + i) % held]
                with self.lock:
                    if key in self.denied or model in self.out.get(key, ()):
                        continue
                    self.attempted.add(key)
                    self.tried.setdefault(key, set()).add(model)
                    stats = self.stats.setdefault(model, {"attempts": 0, "answers": 0, "elapsed_ms": 0})
                    stats["attempts"] += 1
                start_call = time.monotonic()
                try:
                    text = call(key)
                    if not text or (isinstance(text, str) and not text.strip()):
                        raise RuntimeError("empty answer")
                    with self.lock:
                        self.used[key] = self.used.get(key, 0) + 1
                        stats["answers"] += 1
                    _rested(model, None)
                    return text
                except Spent as e:
                    with self.lock:
                        self.out.setdefault(key, set()).add(model)
                    last = e
                except Denied as e:
                    with self.lock:
                        self.denied.add(key)
                    last = e
                except Busy as e:
                    wait = max(wait, e.wait)
                    last = e
                except Exception as e:
                    last = e
                finally:
                    with self.lock:
                        stats["elapsed_ms"] += round(1000 * (time.monotonic() - start_call))
                if isinstance(last, Busy) and last.wide:
                    break  # every key would queue behind the same crowd
            crowded = isinstance(last, Busy) and last.wide
            if not crowded and (last is None or isinstance(last, (Busy, Spent, Denied))) and self.top_up(provider, held):
                continue  # fresh keys: straight on with them
            pause = max(wait, BUSY_WAIT_S * 2 ** round_)
            if not isinstance(last, Busy) or round_ == rounds - 1 or time.monotonic() + pause > until:
                break
            time.sleep(pause)
            round_ += 1
        if isinstance(last, Busy) and not isinstance(last, Unlucky):
            _rested(model, last)
        raise (type(last) if isinstance(last, Busy) else RuntimeError)(f"{model}: {type(last).__name__}: {str(last)[:240]}" if last else f"{model}: quota")

    @property
    def spent(self) -> set[str]:
        """Keys with no room left for anything the job tried on them."""
        return {k for k, ms in self.tried.items() if ms <= self.out.get(k, set())}

    def models_out(self, key: str) -> list[str]:
        """The models out of quota on a key."""
        return sorted(m.split(":", 1)[1] for m in self.out.get(key, ()))

    def top_up(self, provider: str, held: int) -> bool:
        """More of the pool's keys for a caller that has been through `held` of them; True when there are any."""
        if not self.more:
            return False
        with self.asking:  # one caller asks; the others go on with what it got
            if len(self.keys.get(provider, [])) > held:
                return True
            if time.monotonic() - self.asked.get(provider, -MORE_EVERY_S) < MORE_EVERY_S:
                return False
            fresh = [k for k in self.more(provider) if k not in self.keys.get(provider, [])]
            if not fresh:
                self.asked[provider] = time.monotonic()
            with self.lock:
                self.keys.setdefault(provider, []).extend(fresh)
            return bool(fresh)
