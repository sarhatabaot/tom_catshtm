# Roadmap

## Current focus

M2: the Django app (settings loader, views, template tag, panel), working on TOM 2.22 and 3.x.

## Planned milestones

| Milestone | Outcome | Status |
| --- | --- | --- |
| M0 Scaffolding | uv package, Ruff/BasedPyright/pytest-django, agent docs, ADRs, CI matrix (TOM 2.22 + 3.x) | Done |
| M1 Core service | `core`: `CatsHTMConfig`, `cone_search`, `nearest`, `match_many`, `list_catalogs`; result types; error mapping; tests on a synthetic catalog built with `create_catalog` | Done |
| M2 Django app | `settings.CATSHTM` loader, views/URLs (HTML partial + JSON), `{% catshtm_crossmatch target %}`, panel templates; works on TOM 2.22 and 3.x | Not started |
| M3 TOM 3.x integration | `target_detail_tabs`, `include_url_paths`, `nav_items`, `CatsHTMDataService`, `CatsHTMHarvester` | Not started |
| M4 Enrichment | GLADEplus host-galaxy profile (replaces CAST's `associate_galaxy`: name, d_L, z), TargetExtra writer, `catshtm_crossmatch` management command | Not started |
| M5 Docs and release | README, CAST integration guide, CHANGELOG, PyPI release; CAST PR (with approval) | Not started |

## Risks and dependencies

- **Python on CAST:** catsHTM-py needs Python ≥ 3.12, and TOM 2.22 allows < 3.13, so CAST must run **Python 3.12**. To be confirmed on the CAST host.
- **GLADEplus column names:** catsHTM-py 0.6.0's registry names only 6 of GLADEplus's 35 columns (`ra`, `dec`, `pgc`, `z_helio`, `d_l`, `dist_flag`); the rest come back as `col2…col34` with no units. CAST shows text IDs (GWGC, HyperLEDA, 2MASS, wiseX, SDSS-DR16Q), which catsHTM can't hold. M4 will use PGC numbers, unless the catsHTM-py registry names more columns upstream.
- **Process-global `set_locations`** under mod_wsgi/gevent: mitigated in `core` (see architecture).

## Completed milestones

- M0 Scaffolding (2026-12-13).
- M1 Core service (2026-12-13).
