# Roadmap

## Current focus

M1: the Django-free `core` query service.

## Planned milestones

| Milestone | Outcome | Status |
| --- | --- | --- |
| M0 Scaffolding | uv package, Ruff/BasedPyright/pytest-django, agent docs, ADRs, CI matrix (TOM 2.22 + 3.x) | Done |
| M1 Core service | `core`: `CatsHTMConfig`, `cone_search`, `nearest`, `match_many`, `list_catalogs`; result types; error mapping; tests on a synthetic catalog built with `create_catalog` | Not started |
| M2 Django app | `settings.CATSHTM` loader, views/URLs (HTML partial + JSON), `{% catshtm_crossmatch target %}`, panel templates; works on TOM 2.22 and 3.x | Not started |
| M3 TOM 3.x integration | `target_detail_tabs`, `include_url_paths`, `nav_items`, `CatsHTMDataService`, `CatsHTMHarvester` | Not started |
| M4 Enrichment | GLADEplus host-galaxy profile (replaces CAST's `associate_galaxy`: name, d_L, z), TargetExtra writer, `catshtm_crossmatch` management command | Not started |
| M5 Docs and release | README, CAST integration guide, CHANGELOG, PyPI release; CAST PR (with approval) | Not started |

## Risks and dependencies

- **Python on CAST:** catsHTM-py needs Python ≥ 3.12, and TOM 2.22 allows < 3.13, so CAST must run **Python 3.12**. To be confirmed on the CAST host.
- **GLADEplus column names:** CAST uses GLADE IDs (GWGC, HyperLEDA, 2MASS, wiseX, SDSS-DR16Q), `d_L` and `z_helio`. catsHTM catalogs are numeric-only, so the mapping of catsHTM GLADEplus columns to CAST's fields has to be verified against the GLADEplus copy (wao-data and euclid should match).
- **Process-global `set_locations`** under mod_wsgi/gevent: mitigated in `core` (see architecture).

## Completed milestones

- M0 Scaffolding (2026-12-13).
