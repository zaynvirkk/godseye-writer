"""python3 -m godseye_runner.writer  — GodsEye's writer: live Threads batches (make.threads), Threads trials (trial.ideas)
and all Pinterest stills: trials (trial.pins), daily pins (make.pins, upload.pin) and new sheets (make.sheets). It needs no laptop: it runs on GitHub Actions in its own public repository, which
scripts/publish-writer.sh fills from this one (the writer's modules, the Threads and Pinterest kits, its workflow). The
control plane starts a run when such work waits and nobody writes it (control/src/textrunner.ts). WORKERS loops each
lease one job at a time and keep it alive until done, and stop once none has had a job for IDLE_EXIT_S or the run is
too old to finish another (LAST_LEASE_S): GodsEye starts the next run for what is left once this one ends.

Env: GODSEYE_URL, RUNNER_SECRET, SENTRY_DSN (GodsEye's project), RUNNER_ID (default: hostname).
"""
from __future__ import annotations

import os
import socket
import threading
import time

import sentry_sdk

from .client import Client, run_job, scrub
from .ideas import EDIT_BY, TRIAL_IDEAS, make_ideas, make_threads
from .pin_council import MAKE_SHEETS, make_sheets
from .pin_trials import MAKE_PINS, TRIAL_PINS, UPLOAD_PIN, make_pins, upload_pin
from .threads import MAKE_THREADS

MAKERS = {MAKE_THREADS: make_threads, TRIAL_IDEAS: make_ideas, TRIAL_PINS: make_pins, MAKE_PINS: make_pins, MAKE_SHEETS: make_sheets, UPLOAD_PIN: upload_pin}
WORKERS = 6
IDLE_EXIT_S = 60.0  # every minute of a run is an Actions minute
IDLE_POLL_S = 20.0
RUN_S = 240 * 60  # the workflow's timeout-minutes (writer.yml)
LAST_LEASE_S = RUN_S - EDIT_BY - 20 * 60  # no job is leased after this, so each has its EDIT_BY and 20 minutes to report
# (12-26: Stellr's autopilot kept queuing, a run leased one in its fourth hour and was cut off mid-job at 240 minutes)


def work_one(client: Client) -> str:
    job = client.lease(list(MAKERS), False)
    if not job:
        return "idle"
    return run_job(client, job, lambda _lost: MAKERS[job["kind"]](client, job))


def drain(client: Client, stop: float = float("inf")) -> None:
    idle_since = time.monotonic()
    while time.monotonic() - idle_since < IDLE_EXIT_S and time.monotonic() < stop:
        try:
            state = work_one(client)
        except Exception as e:  # control plane unreachable: wait and retry
            print(f"writer: {e}")
            state = "idle"
        if state == "idle":
            time.sleep(IDLE_POLL_S)
        else:
            idle_since = time.monotonic()


def main() -> None:
    sentry_sdk.init(
        dsn=os.environ["SENTRY_DSN"], environment="production", server_name="godseye-writer",
        include_local_variables=False, send_default_pii=False, max_breadcrumbs=0, before_send=scrub,
    )
    client = Client(os.environ["GODSEYE_URL"], os.environ["RUNNER_SECRET"], os.environ.get("RUNNER_ID") or socket.gethostname())
    stop = time.monotonic() + LAST_LEASE_S
    loops = [threading.Thread(target=drain, args=(client, stop), daemon=True) for _ in range(WORKERS)]
    for t in loops:
        t.start()
    for t in loops:
        t.join()
    print("writer: no work left")


if __name__ == "__main__":
    main()
