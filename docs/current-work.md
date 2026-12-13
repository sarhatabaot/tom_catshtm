# Current work and handoffs

This is the **live** record of meaningful active work, not a permanent history. Resolve completed entries and preserve lasting outcomes in the devlog, roadmap, architecture, or ADRs.

For substantial parallel development, use separate files in `docs/current-work/` instead of competing edits to this file. Do not assume a stale entry is abandoned.

## Active tasks

### Task: M5: CAST integration guide and release

- **Status:** Planned
- **Owner:** Next agent or contributor
- **Branch/worktree:** `main` (branch per milestone recommended)
- **Scope:** `docs/cast.md` (new), `README.md`, `CHANGELOG.md` (new), `pyproject.toml` version, CI release job
- **Plan:**
  1. `docs/cast.md`: settings for CAST (`LOCATIONS` on the euclid mount, TOM 2.22, dramatiq or sync), replacing `candidates.gal_association.associate_galaxy` with `tom_catshtm.enrich.associate_galaxy` (both call sites in `candidates/utils.py`; one isn't wrapped in `try`), and what changes in host names (ADR 0005). Check with the user whether `GLADE_for_CAST.csv` was filtered to galaxies with a distance (→ `REQUIRE_DISTANCE`).
  2. Optionally, a CAST command to backfill `Candidate.host_galaxy` with `find_hosts` in batches (CAST's model, so it lives in CAST, not here).
  3. `CHANGELOG.md`, version 0.1.0, `uv build`, a TestPyPI dry run. **Publishing and the CAST PR need the user's approval.**
  4. Possible follow-ups, not yet scheduled: a "Find host galaxy" `target_detail_buttons` action; showing `host_*` extras in the panel.
- **Blockers:** user approval for publishing and for opening a PR on CAST.
- **Next step:** draft `docs/cast.md` against CAST's current `candidates/utils.py`.
