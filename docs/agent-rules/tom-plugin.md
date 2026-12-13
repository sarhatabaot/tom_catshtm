# Rules: TOM Toolkit plugin layer

**Applies to:** everything in `src/tom_catshtm/` outside `core/`, `tests/settings.py` and `tests/web/`.

## Supported TOM versions

- Support **tomtoolkit 2.22.x (Django 4.2, Python 3.12)** and **tomtoolkit 3.x (Django 5.2, Python 3.12–3.13)**. CAST, the first consumer, runs 2.22.1.
- Never import a module that exists only in TOM 3.x at module import time from code that TOM 2.x loads. `tom_dataservices` and `tom_common.default_settings` are 3.x-only: import them lazily, or only from modules that `apps.py` registers through 3.x integration points.
- Every feature must be reachable on 2.x somehow: a template tag (`{% catshtm_crossmatch target %}`) instead of `target_detail_tabs`, and the REST API or the cone-search page instead of the DataService. `include_url_paths`, `nav_items` (template paths, not dicts) and `harvester_classes` work on 2.22 too.

## Integration points (methods on `TomCatshtmConfig`)

| Method | TOM 2.22 | TOM 3.x |
|---|---|---|
| `include_url_paths` | yes | yes |
| `nav_items` | list of template paths | list of `{"partial", "context", "position"}` dicts |
| `target_detail_tabs` | no | yes |
| `data_services` | no (`tom_dataservices` is 3.x) | yes |
| `harvester_classes` | yes (`tom_catalogs`, unless `TOM_HARVESTER_CLASSES` is set) | same; `tom_catalogs` isn't installed by default |

API routes go on `tom_common.api_router.SharedAPIRootRouter` from `urls.py` (both lines). The reference implementation is `TOMToolkit/tom_demoapp/tom_demoapp/apps.py`. Never tell users to `include('tom_catshtm.urls')` by hand: it would mount the URLs twice.

## Conventions

- Templates live under `templates/tom_catshtm/`, and partials under `templates/tom_catshtm/partials/`. The URL namespace is `tom_catshtm`.
- The only configuration source is `settings.CATSHTM`, read through `tom_catshtm.conf.get_settings()`. Core keys belong to `CatsHTMConfig`, and web/task keys to `PluginSettings`; add new keys to one of them and to the README table. Don't add a parallel `DATA_SERVICES['catsHTM']` block; the DataService reads `CATSHTM` itself.
- Views never call catsHTM directly: go through `tom_catshtm.core`. Views translate `core` errors into user messages, never into 500s.
- Views never query catalogs directly: they go through `jobs.request_query()`, which honours `TASK_BACKEND` and the results cache (ADR 0004). Bulk work goes in the management commands (`catshtm_hosts`, `catshtm_crossmatch`) through `enrich.enrich_targets`, never in requests.
- TargetExtra keys: `host_*` for host galaxies (`host_galaxy` marks a target as done) and `<catalog>.<column>` for catalog values (shared by the DataService and `catshtm_crossmatch`). Writers never overwrite values unless asked, and replace a target's keys in one transaction.
- HTML partials return status 200 even for errors (HTMX doesn't swap 4xx/5xx). JSON returns real status codes. Keep the root classes `catshtm-results` plus `catshtm-pending`, `catshtm-error` or `catshtm-done`: users' templates and tests rely on them.
- TOM's `Raise403Middleware` redirects any 403 outside `/api/` (on 2.22, every 403, `/api/` included); HTMX endpoints must answer permission errors themselves (see `views.forbidden`).
- Templates use only classes common to Bootstrap 4 and 5.
- Tests: `tests/settings.py` boots TOM 3.x from `tom_common.default_settings`, or TOM 2.22 from an explicit app list. Use the `catshtm_settings`/`set_catshtm` fixtures and the synthetic catalog; don't hit the network.
- Test the plugin against both TOM lines (see `docs/development.md`).
