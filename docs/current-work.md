# Current work and handoffs

This is the **live** record of meaningful active work, not a permanent history. Resolve completed entries and preserve lasting outcomes in the devlog, roadmap, architecture, or ADRs.

For substantial parallel development, use separate files in `docs/current-work/` instead of competing edits to this file. Do not assume a stale entry is abandoned.

## Active tasks

### Task: Release 0.1.0 and CAST adoption

- **Status:** Waiting for the maintainer
- **Owner:** maintainer (publishing); next agent (follow-ups)
- **Branch/worktree:** `main`
- **Done:** `docs/cast.md`, `CHANGELOG.md`, `release.yml` (tag → PyPI, manual run → TestPyPI), a `test-cast-pins` CI job, README links that work on PyPI. The built wheel passes the suite with CAST's pins and on TOM 3.x. 2026-12-14: retargeted to CAST's `docker-minimal` branch (TOM 2.31.2): fixed `nav_items` for TOM 2.27+, added the `test-cast-docker-pins` CI job, rewrote `docs/cast.md`.
- **Needs approval / the maintainer:**
  1. Push `main` to GitHub, and check that CI is green.
  2. Configure PyPI/TestPyPI trusted publishers and the `pypi`/`testpypi` environments (see `docs/development.md`, Release).
  3. Optionally, a TestPyPI run; then date the CHANGELOG entry and tag `v0.1.0`.
  4. A change on CAST `docker-minimal` following `docs/cast.md`: the dependency, the `GLADEplus` mount, settings, navbar link, app tabs in `target_detail.html`, candidate-page slot. Open question for the maintainer: keep CAST's own GLADE+ reader, or move it onto the plugin (section 5).
  5. Possibly, in catsHTM-py: also look for a local catalog under its wao-data path (`GLADE/plus`), so CAST needs no second mount.
- **Possible follow-ups (not scheduled):** a "Find host galaxy" `target_detail_buttons` action; showing `host_*` extras in the panel; GLADEplus text names, which are planned elsewhere.
