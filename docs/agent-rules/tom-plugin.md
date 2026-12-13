# Rules: TOM Toolkit plugin layer

**Applies to:** everything in `src/tom_catshtm/` outside `core/`, `tests/settings.py` and `tests/web/`.

## Supported TOM versions

- Support **tomtoolkit 2.22.x (Django 4.2, Python 3.12)** and **tomtoolkit 3.x (Django 5.2, Python 3.12–3.13)**. CAST, the first consumer, runs 2.22.1.
- Never import a module that exists only in TOM 3.x at module import time from code that TOM 2.x loads. `tom_dataservices` and `tom_common.default_settings` are 3.x-only: import them lazily, or only from modules that `apps.py` registers through 3.x integration points.
- Every feature must be reachable on 2.x somehow: a template tag (`{% catshtm_crossmatch target %}`) instead of `target_detail_tabs`, a manual `include('tom_catshtm.urls')` instead of `include_url_paths`, and `TOM_HARVESTER_CLASSES` instead of `harvester_classes`.

## Integration points (3.x, methods on `TomCatshtmConfig`)

`target_detail_tabs`, `target_detail_buttons`, `nav_items`, `include_url_paths`, `data_services`, and `harvester_classes`. The reference implementation is `TOMToolkit/tom_demoapp/tom_demoapp/apps.py`.

## Conventions

- Templates live under `templates/tom_catshtm/`, and partials under `templates/tom_catshtm/partials/`. The URL namespace is `tom_catshtm`.
- The only configuration source is `settings.CATSHTM`, read through `tom_catshtm.conf.get_settings()`. Core keys belong to `CatsHTMConfig`, and web/task keys to `PluginSettings`; add new keys to one of them and to the README table. Don't add a parallel `DATA_SERVICES['catsHTM']` block; the DataService reads `CATSHTM` itself.
- Views never call catsHTM directly: go through `tom_catshtm.core`. Views translate `core` errors into user messages, never into 500s.
- Views never query catalogs directly: they go through `jobs.request_query()`, which honours `TASK_BACKEND` and the results cache (ADR 0004). Bulk work goes in the management command.
- HTML partials return status 200 even for errors (HTMX doesn't swap 4xx/5xx). JSON returns real status codes. Keep the root classes `catshtm-results` plus `catshtm-pending`, `catshtm-error` or `catshtm-done`: users' templates and tests rely on them.
- TOM's `Raise403Middleware` redirects any 403 outside `/api/`; HTMX endpoints must answer permission errors themselves (see `views.forbidden`).
- Templates use only classes common to Bootstrap 4 and 5.
- Tests: `tests/settings.py` boots TOM 3.x from `tom_common.default_settings`, or TOM 2.22 from an explicit app list. Use the `catshtm_settings`/`set_catshtm` fixtures and the synthetic catalog; don't hit the network.
- Test the plugin against both TOM lines (see `docs/development.md`).
