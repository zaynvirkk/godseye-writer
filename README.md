# Threads writer

Writes Threads posts for a set of accounts: live batches and idea trials. It runs here on GitHub Actions when its
control plane asks for it, and stops when nothing is left to write.

- `godseye_runner/writer.py` leases jobs and reports results.
- `godseye_runner/ideas.py` is the writers' room. `models.py` calls the models through keys leased per job.
- `threads/<account>.json` holds each account's angles, kept lines and rejections.

This repository is published from a private one; changes made here are overwritten.
