---
name: verify
description: Installs the discogs CLI with uv and drives its commands offline through scripts/drive, checking each prints what docs/feature-map.md says.
---

# Verify the discogs CLI

No server: the app is the `discogs` command. `scripts/drive` runs it in a
fresh `HOME` with no token and the network blocked, so nothing touches the
real `~/.discogs` or the Discogs API.

1. Install:

   ```bash
   uv sync --locked
   ```

2. Drive one command (names from `scripts/drive --list`, one per row of
   `docs/feature-map.md`):

   ```bash
   scripts/drive status
   ```

   Expect `ok   status` and exit 0. Exit 1 means broken (reason on stderr),
   exit 2 means it cannot be driven offline.

3. Drive every command (takes a few minutes):

   ```bash
   scripts/drive --all
   ```

   Expect `14 ok, 1 skipped, 0 failed` and exit 0. The skip is `sync`, which
   needs a real token and the Discogs API. Exit 1 if any feature is broken.

4. Nothing to stop; each run cleans up its temp `HOME`.

The "with data" half of a feature needs a real account (`discogs auth set`, `discogs sync`); only when asked.
