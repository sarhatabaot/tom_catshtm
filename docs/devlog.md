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

### 2026-12-13: M3 TOM integration points and REST API

- **Change:** `TomCatshtmConfig` now provides `include_url_paths` (`catshtm/`), `nav_items` (a navbar link, in the 2.22 or 3.x format), `target_detail_tabs` (a lazy "catsHTM" tab, TOM 3.x), `data_services` (`CatsHTMDataService`, TOM 3.x) and `harvester_classes` (`CatsHTMHarvester`). A DRF API on TOM's shared router: `/api/catshtm/cone/` and `/api/catshtm/targets/<pk>/`, with the same JSON as the HTML endpoints. The cone search's `catalog` became optional (it defaults to the first catalog, as the target endpoint does). The test URLconf only includes `tom_common.urls`, as a real TOM does.
- **Discoveries:** TOM 2.22's `tom_common.urls` already reads `include_url_paths`, and its navbar reads `nav_items` as template paths, so no manual include is needed on 2.x. TOM 2.22's `Raise403Middleware` redirects 403s under `/api/` too; 3.x exempts `/api/`. TOM 3.x's `default_settings` leaves `CRISPY_TEMPLATE_PACK` to the generated project settings. `tom_catalogs` isn't installed by default on 3.x.
- **Verification:** 198 passed / 3 skipped on TOM 3.2.1, including a DataService run through TOM's own create/run/create-target pages. 191 passed / 10 skipped on TOM 2.22.1, where the skips are 3.x-only features. Ruff, format and BasedPyright are clean.

### 2026-12-13: M4 host-galaxy enrichment and bulk cross-matching

- **Change:** `core.hosts` (`HostProfile` with a GLADEplus default, `HostGalaxy`, `find_host`/`find_hosts`) and `core.names` (J-names without astropy; `presenters.source_name` now uses it). `enrich.py`: `associate_galaxy` with CAST's `(name, d_L, z)` shape, `find_host`, `host_*` and `<catalog>.<column>` TargetExtra writers (atomic, no overwrite unless asked), and `enrich_targets` (batched `match_many`). Management commands `catshtm_hosts` and `catshtm_crossmatch`. New `CATSHTM["HOST_GALAXY"]` setting. ADR 0005.
- **Discoveries:** CAST's `associate_galaxy` takes the nearest galaxy in a GLADE CSV within 30″ and names it by GWGC/HyperLEDA/2MASS/wiseX/SDSS text IDs; it stores results on CAST's own `Candidate` model, not on TOM targets. catsHTM's GLADEplus has no text IDs, so hosts are named by PGC. catsHTM-py doesn't depend on astropy, so the core formats names itself.
- **Verification:** 249 passed / 3 skipped on TOM 3.2.1 and 242 passed / 10 skipped on TOM 2.22.1. Ruff, format and BasedPyright are clean. The e2e test on wao-data passes: AT 2017gfo → PGC 45657 at 9.9″, d_L 41.0 Mpc, z 0.00968, dist_flag 3.

### 2026-12-13: M5 CAST guide and release tooling

- **Change:** `docs/cast.md` (install, settings for the euclid mount, replacing `associate_galaxy`, backfilling `Candidate` hosts, navbar and candidate-page integration), `CHANGELOG.md`, `.github/workflows/release.yml` (trusted publishing), a CI job with CAST's pins, PyPI project URLs, and absolute README links.
- **Discoveries:** tom-catshtm resolves with CAST's `requirements.txt` without changing any pin, and only adds catshtm-py, h5py, hdf5storage and tqdm. CAST's navbar has `{% navbar_app_addons %}` inside an HTML comment, which Django still renders, so app links are hidden there. In `process_json_file`, CAST's existing-candidate host lookup isn't wrapped in `try`. CAST candidates aren't TOM targets, so the candidate page uses a position-based results slot.
- **Verification:** the built wheel (not the source tree) passes the suite: 242 passed / 11 skipped with CAST's pins (TOM 2.22.1, Django 4.2.17, numpy 1.26.4, scipy 1.14.1, astropy 5.3.4), and 249 passed / 4 skipped on TOM 3.x with Python 3.13. `twine check --strict` passes for the wheel and sdist.

### 2026-12-14: Retarget CAST to its docker-minimal branch (TOM 2.31)

- **Change:** `nav_items` returns dicts from TOM 2.27 on (`apps.tom_version`, `TABS_AND_NAV_DICTS_SINCE`), not only on 3.x. Test settings add `django_tasks` on TOM 2.x when installed; the target-tab test runs on 2.27+. New CI job `test-cast-docker-pins` with that branch's `app/uv.lock` versions. `docs/cast.md` rewritten for `docker-minimal`, with the old `main` notes kept short at the end.
- **Discoveries:** probing every tomtoolkit 2.22–2.32 wheel: 2.27.0 switched `nav_items` to dicts and added `target_detail_tabs`; 2.x never exempts `/api/` from the 403 redirect. With template-path nav items, TOM 2.31 fails every page that renders `{% navbar_app_addons %}` (`'str' object has no attribute 'get'`), CAST's commented-out tag included. CAST `docker-minimal` already reads GLADE+ from catsHTM with its own h5py code (commit `20497ed`). catsHTM-py expects `<location>/GLADEplus/` but CAST mounts euclid's `GLADE/plus/`; the plugin can't find it there. GLADE+'s own row number is catsHTM column `col2`. CAST's `worker` container doesn't mount the catalogs, and its `target_detail.html` override drops TOM's app tabs.
- **Verification:** 255 passed / 4 skipped on TOM 3.2.1; 249 passed / 10 skipped with CAST `docker-minimal`'s pins on Python 3.12 and 3.13, and on TOM 2.22.1. The navbar test fails on TOM 2.31 without the fix. Adding the wheel to `docker-minimal`'s `app/uv.lock` changes no pin. Against cached GLADEplus data, a `GLADE/plus` layout gives `CatalogNotFound`, a `GLADEplus` folder finds PGC 45657 (GLADE+ 1151336, d_L 41.00982, z 0.00968). Not run against euclid itself.
