# Development log

Record **meaningful completed tasks and significant discoveries**, not every edit or conversation.

### 2026-12-13: M0 scaffolding

- **Change:** uv package `tom-catshtm` (import `tom_catshtm`, `uv_build`, src layout), depending on `tomtoolkit>=2.22.1,<4` and `catshtm-py>=0.6.0,<1`. Added Ruff, BasedPyright, pytest-django, minimal test settings with a smoke test, agent docs adapted from the python-uv starter, ADRs 0001–0003, and a CI matrix.
- **Discoveries:** tomtoolkit 2.22.1 has no `target_detail_tabs` and no `tom_common.default_settings`. Both TOM lines resolve with catshtm-py 0.6.0 on Python 3.12 (2.22.1 → Django 4.2.30 and numpy 1.26.4; 3.2.1 → Django 5.2.20 and numpy 2.1.3). The TOM docs pages for harvesters and integration points return 404, so the source code is the reference.
- **Verification:** see the commit for M0. Ruff, BasedPyright and pytest were run on the 3.x lock, and pytest also against TOM 2.22.1.

### 2026-12-13: M1 core query service

- **Change:** `tom_catshtm.core` adds `CatsHTMConfig` (default wao-data, GLADEplus at 30″), `CatsHTMService` (`cone_search`, `nearest`, `match_many` on top of `catsHTM.match_objects` with `coord_units="deg"`), immutable `CatalogMatch`/`CatalogSource` results in deg/arcsec, and translation of catsHTM/h5py/OS errors into plugin errors. One process-wide lock covers catsHTM's global state, and locations are applied lazily and retried after failures.
- **Discoveries:** `set_locations` checks local folders immediately (so an unmounted path raises), so it must not run at Django startup. Unknown catalog names become paths and URLs, so names are validated. GLADEplus has only 6 named columns in the catsHTM-py 0.6.0 registry.
- **Verification:** 80 tests pass on TOM 3.2.1 and on TOM 2.22.1 (Python 3.12), using a real synthetic catalog built with `create_catalog`. Ruff, format and BasedPyright are clean. The e2e test against wao-data passed (NGC 4993 → PGC 45657, z_helio 0.00968, d_l 41.0 Mpc; first query 0.39 s / 26 MB, then cached).

### 2026-12-13: M2 Django app, HTMX and background queries

- **Change:** `conf.py` (one `CATSHTM` dict for core and web/task settings), `jobs.py` (results-cache flow: each query queued once, pending/done/error outcomes, a worker entry point), and task backends `sync`/`django_tasks`/`dramatiq`/dotted path (`auto` = django-tasks if installed, else sync). Views for a cone-search page plus results and target endpoints, returning HTMX partials that poll while pending, or JSON. `{% catshtm_crossmatch target %}` panel, target permissions for 2.x and 3.x, system checks, `docs/htmx.md`, `docs/background-tasks.md`, ADR 0004. Core gained `check_position`, `CatsHTMService.resolve` and `from_dict` on the results.
- **Discoveries:** TOM 2.22 uses dramatiq and TOM 3.x django-tasks (pinned < 0.7), and both ship htmx with a file-based default cache. django-tasks defers `enqueue` until commit by default, so the task uses `enqueue_on_commit=False`. TOM's `Raise403Middleware` redirects every 403 outside `/api/`, so the HTMX endpoints answer permission errors themselves. django-dramatiq needs `DRAMATIQ_BROKER` before the app loads (the RabbitMQ default needs `pika`).
- **Verification:** 156 tests pass on TOM 3.2.1 (including django-tasks running for real) and on TOM 2.22.1 (including dramatiq on a StubBroker with a real worker thread). `manage.py check` is clean on both. Ruff, format and BasedPyright (with `django-types`) are clean.
