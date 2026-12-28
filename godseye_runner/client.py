"""Signed HTTPS calls to the control plane. Signature: hmac_sha256(secret, f"{ts}.{METHOD}.{path}.{sha256(body)}")."""
from __future__ import annotations

import hashlib
import hmac
import json
import threading
import time
import subprocess
from typing import Callable
from pathlib import Path
import urllib.error
import urllib.request

import sentry_sdk


PACKAGE = Path(__file__).resolve().parent


def source_digest() -> str:
    h = hashlib.sha256()
    for f in sorted(PACKAGE.glob("*.py")):
        h.update(f.name.encode() + b"\0" + f.read_bytes())
    return h.hexdigest()


LOADED = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
SOURCE = source_digest()
try:
    REVISION = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=PACKAGE, text=True, stderr=subprocess.DEVNULL).strip()
except (OSError, subprocess.CalledProcessError):
    REVISION = "source-" + SOURCE[:12]


def signature(secret: str, ts: str, method: str, path: str, body: str) -> str:
    digest = hashlib.sha256(body.encode()).hexdigest()
    return hmac.new(secret.encode(), f"{ts}.{method.upper()}.{path}.{digest}".encode(), hashlib.sha256).hexdigest()


class LeaseLost(Exception):
    """The control plane gave this job to someone else (epoch fence)."""


class Client:
    def __init__(self, base_url: str, secret: str, runner_id: str, timeout: float = 60):
        self.base = base_url.rstrip("/")
        self.secret = secret
        self.runner = runner_id
        self.timeout = timeout

    def post(self, path: str, payload: dict) -> dict:
        body = json.dumps({"runner": self.runner, **payload}, separators=(",", ":"))
        ts = str(int(time.time()))
        req = urllib.request.Request(
            self.base + path,
            data=body.encode(),
            method="POST",
            # Cloudflare refuses Python's default user agent (error 1010) on workers.dev
            headers={"content-type": "application/json", "user-agent": "godseye-runner/1", "x-ge-ts": ts, "x-ge-sig": signature(self.secret, ts, "POST", path, body)},
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            if e.code == 409:
                raise LeaseLost(path) from e
            raise

    def lease(self, kinds: list[str], gpu: bool, project: str | None = None) -> dict | None:
        """The next job of these kinds; with a project, only that project's (a Films run makes one project's films)."""
        version = {"revision": REVISION, "loaded": LOADED, "drift": source_digest() != SOURCE}
        return self.post("/runner/lease", {"kinds": kinds, "gpu": gpu, "version": version, **({"project": project} if project else {})}).get("job")

    def heartbeat(self, job: dict) -> None:
        self.post("/runner/heartbeat", {"job_id": job["id"], "epoch": job["epoch"]})

    def complete(self, job: dict, result: dict) -> None:
        self.post("/runner/complete", {"job_id": job["id"], "epoch": job["epoch"], "result": result})

    def fail(self, job: dict, error: str, retryable: bool) -> bool:
        """True when the job is given up on: a bad payload, or its last try."""
        return bool(self.post("/runner/fail", {"job_id": job["id"], "epoch": job["epoch"], "error": error[:1000], "retryable": retryable}).get("given_up"))

    def credential(self, job: dict, provider: str, exclude: list[str] | None = None, amount: int = 1) -> dict:
        """A pool key reserved for this job (never one of `exclude`'s accounts; `amount` neurons on Cloudflare), or
        {"ok": False, "error": ...} when every account is spent."""
        try:
            return self.post("/runner/credential", {"job_id": job["id"], "epoch": job["epoch"], "provider": provider, "exclude": exclude or [], "amount": amount})
        except urllib.error.HTTPError as e:
            if e.code == 424:
                return json.loads(e.read() or b"{}")
            raise

    def embed(self, job: dict, texts: list[str]) -> list[list[float]]:
        """Vectors from GodsEye's own embedder (Workers AI on its own account), one per text."""
        try:
            return self.post("/runner/embed", {"job_id": job["id"], "epoch": job["epoch"], "texts": texts})["data"]
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"embedder: {e.code} {e.read().decode(errors='replace')[:200]}") from e

    def settle(self, job: dict, ledger_id: int, outcome: str, models_out: list[str] = ()) -> None:
        out = {"models_out": list(models_out)} if models_out else {}
        self.post("/runner/credential/settle", {"job_id": job["id"], "ledger_id": ledger_id, "outcome": outcome, **out})

    def upload_target(self, job: dict, publication_id: str, size: int, content_type: str, cover_s: int | None = None) -> dict:
        return self.post(
            "/runner/upload-target",
            {"job_id": job["id"], "epoch": job["epoch"], "publication_id": publication_id, "size": size, "content_type": content_type, "cover_s": cover_s},
        )


HEARTBEAT_S = 60


class BadJob(ValueError):
    """The payload can't be turned into a safe command. Not retryable."""


def keys(client: "Client", job: dict, provider: str, amount: int = 1, held: list[str] | None = None, limit: int | None = None) -> list[tuple[int, str]]:
    """Every pool key of a provider with room today (at most `limit`), each reserved against this job (`amount` neurons on Cloudflare,
    whose key comes back as "<account id>:<token>"). `held` lists the accounts the job already has, and grows."""
    got, ids = [], held if held is not None else []
    while limit is None or len(got) < limit:
        r = client.credential(job, provider, exclude=ids, amount=amount)
        if not r.get("ok"):
            return got
        got.append((r["ledger_id"], f"{r['account']}:{r['key']}" if r.get("account") else r["key"]))
        ids.append(r["account_id"])
    return got


def scrub(event: dict, _hint: dict) -> dict:
    """Exception text can carry engine output, upstream bodies or keys: Sentry gets only where it failed."""
    for error in (event.get("exception") or {}).get("values", []):
        error["value"] = None
    for key in ("logentry", "extra", "breadcrumbs"):
        event.pop(key, None)
    return event


def report(kind: str, error: Exception) -> None:
    """A job given up on becomes an issue in GodsEye's Sentry project, one per job kind and failure site."""
    with sentry_sdk.new_scope() as scope:
        scope.set_tag("kind", kind)
        scope.fingerprint = ["{{ default }}", kind]
        sentry_sdk.capture_exception(error)


def run_job(client: "Client", job: dict, work: Callable[[threading.Event], dict]) -> str:
    """Keeps a leased job's lease alive while `work` runs (its event is set once the lease is lost), then completes the
    job with what `work` returns, or fails it: retryable unless the payload itself is bad."""
    lost, stop = threading.Event(), threading.Event()

    def beat():
        while not stop.wait(HEARTBEAT_S):
            try:
                client.heartbeat(job)
            except LeaseLost:
                lost.set()
                return
            except Exception:
                pass  # a missed beat is fine; the lease outlives several

    t = threading.Thread(target=beat, daemon=True)
    t.start()
    try:
        client.complete(job, work(lost))
        return "done"
    except (LeaseLost, InterruptedError):
        return "lease_lost"
    except Exception as e:  # a bad payload stays bad; an engine crash, a busy model or a dropped connection is worth another try
        try:
            if client.fail(job, str(e), retryable=not isinstance(e, BadJob)):
                report(job["kind"], e)
        except LeaseLost:
            return "lease_lost"
        return "failed"
    finally:
        stop.set()
        t.join(timeout=1)
