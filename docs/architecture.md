# Architecture

## Purpose and scope

`tom_catshtm` is a TOM Toolkit plugin (a Django app) that lets a TOM run cone searches and cross-matches against **catsHTM HDF5/HTM catalogs** through [catsHTM-py](https://github.com/sarhatabaot/catsHTM) (`catshtm-py` ≥ 0.6). Its first consumer is [CAST](https://github.com/erezimm/CAST) (tomtoolkit 2.22.1 on `main`; 2.31.2 on the `docker-minimal` branch that is about to replace it). CAST is not a typical setup: it reads catalogs from the euclid mount on its own network instead of the default. **GLADEplus host-galaxy association** is the primary use case: it replaces CAST's `candidates/gal_association.associate_galaxy`, which loads a GLADE CSV into memory.

Out of scope: hosting or downloading catalog data (catsHTM-py does this), building catalogs, and alert brokering.

## Components

The design has three layers; see [ADR 0001](decisions/0001-layered-core-and-tom-layer.md).

```
src/tom_catshtm/
  core/            # Django-free. Config, query service, result types, errors, enrichment profiles
  apps.py          # TomCatshtmConfig: URLs, nav link, target tab, DataService, harvester
  conf.py          # settings.CATSHTM → core config + web/task settings
  jobs.py          # results cache, pending/done/error outcomes, worker entry point
  backends/        # sync, django_tasks, dramatiq, dotted-path enqueue functions
  views.py, urls.py, api.py, forms.py, presenters.py, permissions.py, checks.py
  templatetags/, templates/tom_catshtm/
  dataservice.py   # CatsHTMDataService (TOM 3.x only)
  harvester.py     # CatsHTMHarvester (TOM 2.x and 3.x)
  enrich.py        # host lookup (associate_galaxy), TargetExtra writers, batched enrichment
  management/commands/catshtm_hosts.py, catshtm_crossmatch.py
```

Status: M4 is done. `core`, the Django app, the TOM integration points and host-galaxy enrichment are implemented; docs for CAST and a release are M5. See `roadmap.md`.

### Django layer

- `conf.py`: `PluginSettings.from_mapping(settings.CATSHTM)` splits core keys from web keys (`TASK_BACKEND`, `RESULTS_CACHE`, `RESULT_TTL`, `ERROR_TTL`, `PENDING_TTL`, `POLL_INTERVAL`) and rejects unknown keys. `get_settings()`/`get_service()` are cached and reset on `setting_changed`.
- `jobs.py`: `Query` (validated, rounded, hashable into a cache key that includes the locations), `Outcome` (pending/done/error), `request_query()`, `execute()` and `run_query_job()` (the worker entry point). See [ADR 0004](decisions/0004-background-work-and-htmx.md) and `background-tasks.md`.
- `backends/`: enqueue functions for `django_tasks` and `dramatiq`, imported lazily. `tasks.py` lets django-dramatiq discover the actor.
- `views.py`/`urls.py` (namespace `tom_catshtm`): `cone-search` page, `cone-results` and `target-crossmatch` endpoints returning HTMX partials (status 200, even for errors) or JSON (real status codes). See `htmx.md`.
- `api.py`: DRF viewsets registered on TOM's `SharedAPIRootRouter` from `urls.py` (`/api/catshtm/cone/`, `/api/catshtm/targets/<pk>/`). Same JSON and status codes as the HTML endpoints; `views.cone_outcome`/`target_outcome` are shared.
- `apps.py` integration points: `include_url_paths` (`catshtm/`; read by `tom_common.urls` on 2.22 and 3.x), `nav_items` (template paths before TOM 2.27, dicts from 2.27), `target_detail_tabs` (2.27+; `target_tab.html` with `hx-trigger="intersect once"`), `data_services` (3.x) and `harvester_classes` (`tom_catalogs`, both lines).
- `dataservice.py`: `CatsHTMDataService` for TOM 3.x's `tom_dataservices`; imported only through `data_services`. It queries synchronously, as `RunQueryView` expects, and maps plugin errors to `QueryServiceError`. No `build_query_parameters_from_target`, so it isn't offered for reduced-data updates.
- `harvester.py`: `CatsHTMHarvester` parses `[CATALOG:] RA Dec [radius]` (degrees or sexagesimal) and makes the nearest source a target. `presenters.source_name` names sources (`GLADEplus J130947.71-232301.8`) for both.
- `enrich.py`: `find_host`/`associate_galaxy` (CAST's `(name, d_L, z)` shape) with the `HOST_GALAXY` profile; `write_host_extras` (`host_*` keys, `host_galaxy` marks a target as done) and `write_source_extras` (`<catalog>.<column>`, the DataService's keys), each atomic per target; `enrich_targets` batches positions into one `match_many` call per batch. The management commands `catshtm_hosts` and `catshtm_crossmatch` wrap it. See [ADR 0005](decisions/0005-host-galaxy-association.md).
- `templatetags/catshtm_tags.py`: `{% catshtm_crossmatch target [catalogs] %}`. `permissions.py`: `get_visible_target()`, which uses `targets_for_user` on 3.x and guardian `view_target` on 2.x.
- `checks.py`: system checks E001 (invalid `CATSHTM`), E002 (bad `TASK_BACKEND`), E003 (unknown `RESULTS_CACHE`), W001 (queue with a non-shared cache).

### Core API (`tom_catshtm.core`)

- `CatsHTMConfig(locations, cache_dir, catalogs, verify_tls, max_radius_arcsec)` is frozen and validated on construction. `CatsHTMConfig.from_mapping(settings.CATSHTM)` takes upper-case keys and rejects unknown ones. Defaults: `locations=("https://wao-data.org/catsHTM",)`, `cache_dir="~/.cache/catsHTM"`, `catalogs={"GLADEplus": 30.0}`, `max_radius_arcsec=3600`.
- `CatsHTMService(config)` offers `cone_search(ra, dec, catalog=None, radius_arcsec=None) -> CatalogMatch`, `nearest(...) -> CatalogSource | None` and `match_many(ra[], dec[], catalogs, radius_arcsec, nearest=True) -> {catalog: [CatalogMatch per position]}`. A `None` catalog or radius takes the config's default.
- `CatalogMatch`: `sources` (nearest first), `n_within`, `units`, `nearest`, `to_dict()`. `CatalogSource`: `ra`/`dec` in deg, `distance_arcsec`, `columns` (NaN → `None`), `get()`, `to_dict()`.
- Errors: `CatsHTMPluginError` is the base of `ConfigurationError`, `InvalidQuery` (also a `ValueError`), `CatalogNotFound` and `CatalogUnavailable`.
- Host galaxies (`core.hosts`): `HostProfile` (GLADEplus columns by default; `HostProfile.from_mapping(CATSHTM["HOST_GALAXY"])`), `find_host`/`find_hosts` → `HostGalaxy` (`name`, `identifier`, `ra`, `dec`, `separation_arcsec`, `redshift`, `distance_mpc`, `distance_flag`, `as_tuple()`). `core.names.jname`/`source_name` give IAU-style names without astropy.
- Catalog names must match `^[A-Za-z0-9][A-Za-z0-9_+-]{0,63}$`, because catsHTM turns them into paths and URLs.

## Dependencies and boundaries

- `core` → `catsHTM` (and numpy). Never Django.
- Django/TOM layer → `core`, `tom_targets`, `tom_common`; plus `tom_dataservices` lazily, and only on 3.x.
- Data: catsHTM reads HDF5 files from the locations in `settings.CATSHTM["LOCATIONS"]`. **The default is the wao-data server** (`https://wao-data.org/catsHTM`), with only the files a query needs downloaded into catsHTM's cache (`CACHE_DIR`, default `~/.cache/catsHTM`). Sites with their own copy, such as CAST on the euclid mount, list a local folder in `LOCATIONS` instead.
- Units at every public boundary: degrees and arcsec. Radians appear only inside `core` ([ADR 0003](decisions/0003-units-and-query-path.md)).

### Supported platforms

| TOM | Django | Python | Target-detail panel | URLs |
|---|---|---|---|---|
| 2.22 to 2.26 (CAST `main`) | 4.2 | 3.12 | `{% catshtm_crossmatch target %}` template tag | `include_url_paths` |
| 2.27+ (CAST `docker-minimal`: 2.31) | 4.2 | 3.12, 3.13 | `target_detail_tabs` (or the tag) | `include_url_paths` |
| 3.x | 5.2 | 3.12, 3.13 | `target_detail_tabs` (or the tag) | `include_url_paths` |

See [ADR 0002](decisions/0002-support-tom-2-and-3.md).

## Operational considerations

- `catsHTM.set_locations` and catsHTM's caches are process-global, and CAST runs mod_wsgi and gevent. `core` serializes **every** catsHTM call behind one process-wide `RLock`, and (re)applies the locations lazily inside it when the config's `(locations, cache_dir)` changes. A failed apply (for example an unmounted folder) is retried on the next query, and Django startup never touches catsHTM. Trade-off: one catsHTM query at a time per process, which is acceptable at TOM scale.
- The download timeout (catsHTM's 120 s per file) is not configurable through `match_objects`.
- A single-target query is fast once its trixel is local. With the wao-data default, the first query in a region downloads about 2 MB of index plus about 20 MB of trixel, so requests need a timeout and a clear "downloading" message. Bulk enrichment uses `match_objects` from a management command, not from requests.
- Missing catalogs, unreachable servers and unreadable folders produce user-facing messages, never HTTP 500 errors.

## Related decisions

- [0001: Layered core and TOM layer](decisions/0001-layered-core-and-tom-layer.md)
- [0002: Support TOM 2.22 and 3.x](decisions/0002-support-tom-2-and-3.md)
- [0003: Degrees/arcsec at the boundary; `match_objects` as the query path](decisions/0003-units-and-query-path.md)
- [0004: Background work through a shared results cache, and HTMX partials](decisions/0004-background-work-and-htmx.md)
- [0005: Host-galaxy association from GLADEplus through catsHTM](decisions/0005-host-galaxy-association.md)
