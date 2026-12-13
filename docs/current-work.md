# Current work and handoffs

This is the **live** record of meaningful active work, not a permanent history. Resolve completed entries and preserve lasting outcomes in the devlog, roadmap, architecture, or ADRs.

For substantial parallel development, use separate files in `docs/current-work/` instead of competing edits to this file. Do not assume a stale entry is abandoned.

## Active tasks

### Task: M1: core query service

- **Status:** Planned
- **Owner:** Next agent or contributor
- **Branch/worktree:** `main` (branch per milestone recommended)
- **Scope:** `src/tom_catshtm/core/{config,service,results,errors}.py`, `tests/core/`
- **Plan:**
  1. `CatsHTMConfig` (frozen dataclass): `locations` (default `["https://wao-data.org/catsHTM"]`), `cache_dir` (default catsHTM's `~/.cache/catsHTM`), `catalogs` (name → default radius arcsec, with GLADEplus first), `verify_tls`, `max_radius_arcsec`.
  2. `apply_locations(config)`: idempotent, locked call to `catsHTM.set_locations`.
  3. `cone_search(ra_deg, dec_deg, radius_arcsec, catalog)` → `CatalogResult` (rows, column names, units, distances in arcsec, RA/Dec in degrees).
  4. `nearest(...)` and `match_many(ra[], dec[], catalogs, radius)` on top of `catsHTM.match_objects(coord_units="deg")`.
  5. `errors.py`: wrap catsHTM, h5py and OS errors.
  6. Tests: input validation, unit conversion, error mapping (mocked), and an integration test on a catalog built with `catsHTM.create_catalog` in `tmp_path`.
- **Blockers:** none. Confirming CAST's Python version (3.12 required) can wait until M2.
- **Next step:** create `core/config.py` and its tests.
