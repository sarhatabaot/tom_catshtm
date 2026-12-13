# Current work and handoffs

This is the **live** record of meaningful active work, not a permanent history. Resolve completed entries and preserve lasting outcomes in the devlog, roadmap, architecture, or ADRs.

For substantial parallel development, use separate files in `docs/current-work/` instead of competing edits to this file. Do not assume a stale entry is abandoned.

## Active tasks

### Task: Release 0.1.0 and CAST adoption

- **Status:** Waiting for the maintainer
- **Owner:** maintainer (publishing); next agent (follow-ups)
- **Branch/worktree:** `main`
- **Done:** `docs/cast.md`, `CHANGELOG.md`, `release.yml` (tag → PyPI, manual run → TestPyPI), a `test-cast-pins` CI job, README links that work on PyPI. The built wheel passes the suite with CAST's pins and on TOM 3.x.
- **Needs approval / the maintainer:**
  1. Push `main` to GitHub, and check that CI is green.
  2. Configure PyPI/TestPyPI trusted publishers and the `pypi`/`testpypi` environments (see `docs/development.md`, Release).
  3. Optionally, a TestPyPI run; then date the CHANGELOG entry and tag `v0.1.0`.
  4. A PR on CAST following `docs/cast.md`: settings, the import swap, `try` around the existing-candidate call, navbar link, candidate-page slot. Needs the euclid mount path, and whether `GLADE_for_CAST.csv` was filtered to galaxies with a distance (→ `REQUIRE_DISTANCE`).
- **Possible follow-ups (not scheduled):** a "Find host galaxy" `target_detail_buttons` action; showing `host_*` extras in the panel; GLADEplus text names, which are planned elsewhere.
