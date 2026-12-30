"""trial.tiktok: a whole TikTok story film made by GodsEye alone and shown to the owner on Trials. Books nothing.

Each project has its own engine (ENGINES), called in place: Dreadr's (dreadr.paper.make: story, gates, direction, drawings, voices, sound,
checks) and Empyr's (empyr_reels.auto.make: a true business story on the night cork board, rendered on the press in this repository).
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


def copies(film: Path, folder: Path) -> tuple[bytes, bytes, int]:
    """(the film at its full 1080 by 1920, the size it is posted at, its first picture as a JPEG, seconds); about 20 MB at most, so
    KEPT films fit the free database (control/src/toktrials.ts)"""
    small, still = folder / "small.mp4", folder / "still.jpg"
    run = lambda *a: subprocess.run(["ffmpeg", "-y", "-v", "error", *map(str, a)], check=True)  # noqa: E731
    run("-i", film, "-vf", "scale=1080:1920:flags=lanczos", "-c:v", "libx264", "-preset", "slow", "-crf", "23", "-maxrate", "2500k", "-bufsize", "5000k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", small)
    run("-ss", "1", "-i", film, "-frames:v", "1", "-vf", "scale=720:1280:flags=lanczos", "-q:v", "4", still)
    seconds = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(small)]))
    return small.read_bytes(), still.read_bytes(), round(seconds)


def upload(client: Client, job: dict, story: str, data: bytes) -> None:
    for n in range(0, len(data), PART):
        client.post("/runner/film-part", {"job_id": job["id"], "epoch": job["epoch"], "story_id": story, "part": n // PART, "bytes": len(data), "data": base64.b64encode(data[n:n + PART]).decode()})


def make_film(client: Client, job: dict, make, models: list[str], tags: str, log=print) -> dict:
    p = job["payload"]
    until = time.monotonic() + PATIENCE_S

    def body(ask) -> dict:
        got = make(patient(ask, until, log), list(p.get("avoid") or []), list(p.get("marks") or []), log)
        with tempfile.TemporaryDirectory() as tmp:
            film, still, seconds = copies(Path(got["file"]), Path(tmp))
        upload(client, job, got["id"], film)
        return {"stories": [{"id": got["id"], "title": got["title"], "caption": f"{got['caption']} {tags}", "script": got["script"], "seconds": seconds, "still": base64.b64encode(still).decode()}], "checks": got["checks"]}

    return with_keys(client, job, models, body, log)


def told(work, notes: Path, progress: Path):
    """`work`, whose failure says how far the film got: the notes are out of reach once the run ends. A crowded model that
    left the film further on than it was is no failed try, nor is a free allowance that hasn't come back yet: GodsEye reads GOES_ON and starts another run (jobs.ts failJob)."""
    stood = progress.read_bytes() if progress.exists() else b""
    try:
        return work()
    except RuntimeError as e:
        further = "quota" in str(e) or crowded(e) and progress.exists() and progress.read_bytes() != stood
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
            end = run_job(client, job, lambda _lost: told(lambda: make_film(client, job, made.make, made.MODELS, tags, log), notes, engine / progress))
        print(job["id"], end)


if __name__ == "__main__":
    main()
