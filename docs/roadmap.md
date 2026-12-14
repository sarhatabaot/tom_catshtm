# Roadmap

## Current focus

Releasing 0.1.0 (waiting on the maintainer: trusted-publisher setup, push and tag), then CAST adoption.

## Planned milestones

| Milestone | Outcome | Status |
| --- | --- | --- |
| M0 Scaffolding | uv package, Ruff/BasedPyright/pytest-django, agent docs, ADRs, CI matrix (TOM 2.22 + 3.x) | Done |
| M1 Core service | `core`: `CatsHTMConfig`, `cone_search`, `nearest`, `match_many`, `list_catalogs`; result types; error mapping; tests on a synthetic catalog built with `create_catalog` | Done |
| M2 Django app | `settings.CATSHTM` loader, views/URLs (HTML partial + JSON), `{% catshtm_crossmatch target %}`, panel templates; works on TOM 2.22 and 3.x; HTMX partials with polling; background queries (sync, django-tasks, dramatiq, dotted path) through a shared results cache | Done |
| M3 TOM integration | `target_detail_tabs`, `include_url_paths`, `nav_items`, `CatsHTMDataService`, `CatsHTMHarvester`, REST API on `/api/` | Done |
| M4 Enrichment | GLADEplus host-galaxy profile (replaces CAST's `associate_galaxy`: name, d_L, z), TargetExtra writer, `catshtm_hosts` and `catshtm_crossmatch` management commands | Done |
| M5 Docs and release | README, CAST integration guide (`docs/cast.md`), CHANGELOG, release workflow; PyPI release and CAST PR (with approval) | Docs and tooling done; release pending approval |

## Later: what catsHTM-py 0.6 also offers

From reading the catsHTM-py source (public API in `catsHTM/script.py`):

- `download_catalog(name, catalogs_dir, ...)`: a whole catalog, resumable. Candidate for a `catshtm_download` management command for sites that want a local copy.
- `locate(name)` and `clear_downloads(name)`: show which copy is used, and refresh downloads. Candidates for an admin/status page or a command.
- `xmatch_2cats(cat1, cat2, radius)`: catalog-to-catalog cross-match; out of scope for targets.
- `read_ztf_HDF_matched(...)` with `ztfSrcLCDR1`: ZTF DR1 light curves. Candidate for a photometry DataService (`query_photometry`).
- `create_catalog(...)`: build a catsHTM catalog from a table. Could let a TOM publish its own target list as a catalog.
- Downloads are atomic (temp file plus rename), so web and worker processes can share `CACHE_DIR`.

## Risks and dependencies

- **Python on CAST:** confirmed Python 3.12 (2026-12-13), which is required.
- **CAST is moving to TOM 2.31** (its `docker-minimal` branch, 2026-12-14), which already finds GLADE+ hosts with its own h5py reader and names them from a SQLite lookup. Whether CAST keeps that reader or uses the plugin's lookup is CAST's choice ([cast.md](cast.md), section 5).
- **catsHTM-py's folder for GLADEplus** is `GLADEplus/`, but euclid (like wao-data) keeps it in `GLADE/plus/`. Until catsHTM-py also looks there, CAST needs a second mount ([cast.md](cast.md), section 2). Not verified on euclid itself.
- **403s on TOM 2.x** are redirected to login by `Raise403Middleware`, even under `/api/`. TOM 3.x leaves `/api/` alone, so its API clients get real 403s.
- **GLADEplus text names:** the maintainer accepted PGC-based host names (2026-12-13); text names (GWGC, HyperLEDA, 2MASS, ...) will be added some other way, outside this plugin's current scope.
- **GLADEplus column names:** catsHTM-py 0.6.0's registry names only 6 of GLADEplus's 35 columns (`ra`, `dec`, `pgc`, `z_helio`, `d_l`, `dist_flag`); the rest come back as `col2…col34` with no units. CAST shows text IDs (GWGC, HyperLEDA, 2MASS, wiseX, SDSS-DR16Q), which catsHTM can't hold. Host names use PGC numbers ([ADR 0005](decisions/0005-host-galaxy-association.md)), unless the catsHTM-py registry names more columns upstream.
- **Process-global `set_locations`** under mod_wsgi/gevent: mitigated in `core` (see architecture).

## Completed milestones

- M0 Scaffolding (2026-12-13).
- M1 Core service (2026-12-13).
- M2 Django app with HTMX and background tasks (2026-12-13).
- M3 TOM integration points and REST API (2026-12-13).
- M4 Host-galaxy enrichment and bulk cross-match commands (2026-12-13).
- M5 docs and release tooling (2026-12-13); the release itself is pending.
