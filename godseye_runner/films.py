"""trial.tiktok: a whole TikTok story film made by GodsEye alone and shown to the owner on Trials. Books nothing.

Each project has its own engine (ENGINES), called in place: Dreadr's (dreadr.paper.make: story, gates, direction, drawings, voices, sound,
checks) and Empyr's (empyr_reels.auto.make: a true business story on the night cork board, rendered on the press in this repository). An engine's
CARDS names the pool of graphics cards it borrows.
It needs no laptop: a run fetches the job's engine from GodsEye's database, where scripts/publish-engine.py puts it, into ENGINE.
`python3 -m godseye_runner.films` makes the films that wait, then stops. A free model that is crowded is waited for; a film that fails is tried
again from the stage it reached (the workflow keeps the stages between runs)."""
from __future__ import annotations

import base64
import contextlib
import importlib
import io
import os
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

import sentry_sdk

from .client import BadJob, Client, run_job, scrub
from .threads import with_keys

TRIAL_TIKTOK = "trial.tiktok"
PART = 512 * 1024  # FILM_PART in control/src/toktrials.ts
PATIENCE_S = 5 * 3600.0  # of the six hours an Actions run may take
WAIT_S = 120.0
FINISH_S = 1.5 * 3600  # what a film still needs once its voices are read
GOES_ON = "goes on next run: "
ENGINES = {  # project: (module, the file that shows how far a film got, its hashtags)
    "dreadr": ("dreadr.paper.make", "out/paper/making.json", "#scarystories #horrortok #storytime"),
    "empyr": ("empyr_reels.auto.make", "out/empyr/making.json", "#business #entrepreneur #history"),
}


def fetch_engine(client: Client, project: str, folder: Path) -> str:
    """Unpacks the project's engine into `folder` and returns its version."""
    first = client.post("/runner/film-engine", {"project": project, "part": 0})
    rest = [client.post("/runner/film-engine", {"project": project, "part": n}) for n in range(1, first["parts"])]
    if any((p["version"], p["parts"]) != (first["version"], first["parts"]) for p in rest):
        raise RuntimeError("the engine changed while it was fetched")
    folder.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(b"".join(base64.b64decode(p["data"]) for p in [first, *rest])), mode="r:gz") as t:
        t.extractall(folder, filter="data")
    return first["version"]


def crowded(e: Exception) -> bool:
    return any(w in str(e) for w in ("Busy", "Unlucky", "Full", "Spent", "quota", "empty answer"))


def patient(ask, until: float, log=print, sleep=time.sleep):
    """A crowded or resting model is asked again until `until`; anything else is raised at once."""
    def call(model: str, prompt: str, **how):
        while True:
            try:
                return ask(model, prompt, until=until, **how)
            except RuntimeError as e:
                if not crowded(e) or time.monotonic() > until:
                    raise
                log(f"  waiting for {model}: {str(e)[:140]}")
                sleep(WAIT_S)
    return call


class Cards:
    """Lends an engine the pool's keys to a free graphics card, one per account, and settles them when the run ends."""

    def __init__(self, client: Client, job: dict, provider: str, until: float):
        self.client, self.job, self.provider, self.until, self.lent = client, job, provider, until, []

    def key(self, account: str | None = None) -> tuple[str, str]:
        """(account, key): this account's, or any that still has hours."""
        while not (mine := [x for x in self.lent if (x["account"] == account if account else x["outcome"] != "exhausted")]):
            got = self.client.credential(self.job, self.provider, [x["account_id"] for x in self.lent])
            if not got.get("ok"):
                raise LookupError(f"no {self.provider} key for {account}") if account else RuntimeError(f"no {self.provider} key with hours left: quota")
            self.lent.append({**got, "outcome": "unused"})
        if mine[0]["outcome"] == "unused":
            mine[0]["outcome"] = "ok"
        return mine[0]["account"], mine[0]["key"]

    def out(self, account: str) -> None:
        next(x for x in self.lent if x["account"] == account)["outcome"] = "exhausted"

    def settle(self, log=print) -> None:
        for x in self.lent:
            try:
                self.client.settle(self.job, x["ledger_id"], x["outcome"])
            except Exception:
                log(f"settlement {x['ledger_id']} uncertain")


def copies(film: Path, folder: Path) -> tuple[bytes, bytes, int]:
    """(the film at 720 by 1280, its first picture as a JPEG, seconds)"""
    small, still = folder / "small.mp4", folder / "still.jpg"
    run = lambda *a: subprocess.run(["ffmpeg", "-y", "-v", "error", *map(str, a)], check=True)  # noqa: E731
    run("-i", film, "-vf", "scale=720:1280:flags=lanczos", "-c:v", "libx264", "-preset", "slow", "-crf", "25", "-maxrate", "1500k", "-bufsize", "3000k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", small)
    run("-ss", "1", "-i", film, "-frames:v", "1", "-vf", "scale=720:1280:flags=lanczos", "-q:v", "4", still)
    seconds = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(small)]))
    return small.read_bytes(), still.read_bytes(), round(seconds)


def upload(client: Client, job: dict, story: str, data: bytes) -> None:
    for n in range(0, len(data), PART):
        client.post("/runner/film-part", {"job_id": job["id"], "epoch": job["epoch"], "story_id": story, "part": n // PART, "bytes": len(data), "data": base64.b64encode(data[n:n + PART]).decode()})


def make_film(client: Client, job: dict, make, models: list[str], tags: str, log=print, cards: str | None = None) -> dict:
    p = job["payload"]
    until = time.monotonic() + PATIENCE_S
    lender = Cards(client, job, cards, until - FINISH_S) if cards else None

    def body(ask) -> dict:
        got = make(patient(ask, until, log), list(p.get("avoid") or []), list(p.get("marks") or []), log, *([lender] if lender else []))
        with tempfile.TemporaryDirectory() as tmp:
            film, still, seconds = copies(Path(got["file"]), Path(tmp))
        upload(client, job, got["id"], film)
        return {"stories": [{"id": got["id"], "title": got["title"], "caption": f"{got['caption']} {tags}", "script": got["script"], "seconds": seconds, "still": base64.b64encode(still).decode()}], "checks": got["checks"]}

    try:
        return with_keys(client, job, models, body, log)
    finally:
        if lender:
            lender.settle(log)


def told(work, notes: Path, progress: Path):
    """`work`, whose failure says how far the film got: the notes are out of reach once the run ends. A crowded model that
    left the film further on than it was is no failed try, nor is a free allowance that hasn't come back yet or a wait in Kaggle's queue (12-28: over 11 hours): GodsEye reads GOES_ON and starts another run (jobs.ts failJob)."""
    stood = progress.read_bytes() if progress.exists() else b""
    try:
        return work()
    except RuntimeError as e:
        further = "quota" in str(e) or "queued on Kaggle" in str(e) or crowded(e) and progress.exists() and progress.read_bytes() != stood
        lines = [x[:160] for x in notes.read_text().splitlines() if "waiting for" not in x] if notes.exists() else []
        e.args = (f"{GOES_ON if further else ''}{str(e)[:300]} | got to: {' / '.join(lines[-4:]) or 'nothing yet'}",)
        raise


def main() -> None:
    sentry_sdk.init(dsn=os.environ["SENTRY_DSN"], environment="production", server_name="godseye-films",
                    include_local_variables=False, send_default_pii=False, max_breadcrumbs=0, before_send=scrub)
    client = Client(os.environ["GODSEYE_URL"], os.environ["RUNNER_SECRET"], os.environ.get("RUNNER_ID") or socket.gethostname())
    engine = Path(os.environ["ENGINE"])
    if job := client.lease([TRIAL_TIKTOK], False, os.environ["PROJECT"]):  # one film a run, of the project the run was started for
        project = job["payload"].get("project")
        if project not in ENGINES:
            def refuse(_lost):
                raise BadJob(f"no film engine for {project}")
            print(job["id"], run_job(client, job, refuse))
            return
        module, progress, tags = ENGINES[project]
        print("engine", project, fetch_engine(client, project, engine))
        sys.path.insert(0, str(engine))
        made = importlib.import_module(module)
        notes = engine / "out" / f"{job['id']}.log"  # these runs are public, so the story stays out of their log
        notes.parent.mkdir(parents=True, exist_ok=True)

        def log(*a):
            with notes.open("a") as f:
                print(time.strftime("%H:%M"), *a, file=f)
        with notes.open("a") as f, contextlib.redirect_stdout(f):  # the engine's own prints too
            end = run_job(client, job, lambda _lost: told(lambda: make_film(client, job, made.make, made.MODELS, tags, log, getattr(made, "CARDS", None)), notes, engine / progress))
        print(job["id"], end)


if __name__ == "__main__":
    main()
