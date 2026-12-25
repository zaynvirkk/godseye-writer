"""make.threads and trial.ideas share this: the project's Threads kit (threads/<project>.json), the checks every post
passes in code, the line-up and the pool keys. The engine itself is ideas.py (docs/AUTOPILOT.md)."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Callable

from .client import BadJob, keys
from .models import Models

MAKE_THREADS = "make.threads"
KITS = Path(__file__).resolve().parents[1] / "threads"
MAX = 500

PROBLEMS = [
    (re.compile(r"https?:|www\.|\b[a-z0-9-]+\.(com|app|life|club|io|co)\b", re.I), "has a link"),
    (re.compile(r"(^|\s)[#@]\w"), "has a hashtag or an @name"),
    (re.compile(r"\*\*|__|^#+ ", re.M), "has markdown"),
    (re.compile("[–—]"), "has a long dash"),
    (re.compile(r"\b(like|share|repost|follow|comment) if\b|\b(comment|type|reply|drop)( a)? [\"“']?(yes|me|amen|below)\b|\btag (someone|a friend)\b|\bfollow (for|us|me)\b|\blink in bio\b|\bagree\?", re.I), "is engagement bait"),
    (re.compile(r"\b(AI|chatgpt|generated)\b"), "mentions AI"),
]
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")


def load_kit(project: str) -> dict:
    f = KITS / f"{project}.json"
    if not re.fullmatch(r"[a-z]+", project) or not f.is_file():
        raise BadJob(f"no Threads kit for {project}")
    return {**json.loads(f.read_text()), "project": project}


def problems(kit: dict, text: str) -> list[str]:
    """What stops a post's words going out, whoever wrote them."""
    if not text.strip():
        return ["has no text"]
    out = [why for rx, why in PROBLEMS if rx.search(text)]
    if len(text) > MAX:
        out.append(f"is {len(text)} characters; the limit is {MAX}")
    if len(EMOJI.findall(text)) > 1:
        out.append("has more than one emoji")
    return out + [f"uses the word '{w}'" for w in kit["banned"] if re.search(rf"\b{re.escape(w)}\b", text, re.I)]


# A day's quota is per model on these, so a model running out is marked against the key and the key stays for the rest
# (12-25: Threads' Gemma on the Gemini keys, whose other models write the reels).
PER_MODEL = {"gemini", "groq", "nim"}


def with_keys(client, job: dict, models: list[str], body: Callable[[Models], dict], log=print) -> dict:
    """Runs `body` with a pool key of every provider the models need (more join as they come free mid-run) and settles
    each key with how it went, whatever happens."""
    started = time.monotonic()
    leased: dict[str, list[tuple[int, str]]] = {}
    held: dict[str, list[str]] = {}
    ask = None

    def more(provider: str) -> list[str]:  # keys added to the pool, or back from rest, since the batch began
        got = keys(client, job, provider, 1, held.setdefault(provider, []))
        leased.setdefault(provider, []).extend(got)
        return [k for _, k in got]

    try:
        for provider in dict.fromkeys(m.split(":", 1)[0] for m in models):
            leased[provider] = keys(client, job, provider, 1, held.setdefault(provider, []))
        first = models[0].split(":", 1)[0]
        if not leased[first]:
            raise RuntimeError(f"no {first} key with room today: quota")
        ask = Models({provider: [k for _, k in got] for provider, got in leased.items()}, more=more, embed=lambda texts: client.embed(job, texts))
        return {**body(ask), "seconds": round(time.monotonic() - started), "models": ask.stats}
    finally:
        for provider, lid, key in [(p, *x) for p, got in leased.items() for x in got]:
            if not ask:
                outcome = "unused"
            elif key in ask.denied:
                outcome = "denied"
            elif key in ask.spent and provider not in PER_MODEL:
                outcome = "spent_after_use" if key in ask.used else "exhausted"
            else:
                outcome = "ok" if key in ask.used else "unknown" if key in ask.attempted else "unused"
            try:
                client.settle(job, lid, outcome, ask.models_out(key) if ask else [])
            except Exception:
                log(f"settlement {lid} uncertain")


