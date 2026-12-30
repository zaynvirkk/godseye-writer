# Threads writer

Writes Threads posts and Pinterest pins for a set of accounts: live Threads batches and trials of both. It runs here on GitHub Actions when its
control plane asks for it, and stops when nothing is left to write.

- `godseye_runner/writer.py` leases jobs and reports results.
- `godseye_runner/ideas.py` is the writers' room. `models.py` calls the models through keys leased per job. `series.py` builds the number
  and letter series puzzles in code, proves each one hard and draws it as the post's picture.
- `godseye_runner/pin_trials.py` makes a Pinterest trial, `sheets.py` picks its sheets (`pins/sheets`), `workouts.py` plans its workouts, `pin_pages.py` draws each pin and `pin_marks.py` marks it; `pins/<account>.json` holds
  what measured pins showed for each account. Icons are Lucide's (ISC licence).
- `godseye_runner/films.py` makes a short film with an engine it fetches from the control plane.
- `.github/workflows/press.yml` renders films a frame range per machine; each job is a short-lived `press-*` branch holding what it needs.
- `threads/<account>.json` holds each account's angles, kept lines and rejections.

This repository is published from a private one; changes made here are overwritten.
