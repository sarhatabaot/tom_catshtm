# Architecture

## Purpose and scope

`tom_catshtm` is a TOM Toolkit plugin (a Django app) that lets a TOM run cone searches and cross-matches against **catsHTM HDF5/HTM catalogs** through [catsHTM-py](https://github.com/sarhatabaot/catsHTM) (`catshtm-py` ≥ 0.6). Its first consumer is [CAST](https://github.com/erezimm/CAST) (tomtoolkit 2.22.1). CAST is not a typical setup: it reads catalogs from the euclid mount on its own network instead of the default. **GLADEplus host-galaxy association** is the primary use case: it replaces CAST's `candidates/gal_association.associate_galaxy`, which loads a GLADE CSV into memory.

Out of scope: hosting or downloading catalog data (catsHTM-py does this), building catalogs, and alert brokering.

## Components

The design has three layers; see [ADR 0001](decisions/0001-layered-core-and-tom-layer.md).

```
src/tom_catshtm/
  core/            # Django-free. Config, query service, result types, errors, enrichment profiles
  apps.py          # TomCatshtmConfig; TOM 3.x integration points
  settings.py      # settings.CATSHTM → core config
  views.py, urls.py, templatetags/, templates/tom_catshtm/
  dataservice.py   # CatsHTMDataService (TOM 3.x only)
  harvester.py     # CatsHTMHarvester (TOM 2.x and 3.x)
  enrich.py        # write results to TargetExtra
  management/commands/catshtm_crossmatch.py
```

Status: M0 (scaffolding) is done, and only `apps.py` exists so far. See `roadmap.md`.

## Dependencies and boundaries

- `core` → `catsHTM` (and numpy). Never Django.
- Django/TOM layer → `core`, `tom_targets`, `tom_common`; plus `tom_dataservices` lazily, and only on 3.x.
- Data: catsHTM reads HDF5 files from the locations in `settings.CATSHTM["LOCATIONS"]`. **The default is the wao-data server** (`https://wao-data.org/catsHTM`), with only the files a query needs downloaded into catsHTM's cache (`CACHE_DIR`, default `~/.cache/catsHTM`). Sites with their own copy, such as CAST on the euclid mount, list a local folder in `LOCATIONS` instead.
- Units at every public boundary: degrees and arcsec. Radians appear only inside `core` ([ADR 0003](decisions/0003-units-and-query-path.md)).

### Supported platforms

| TOM | Django | Python | Target-detail panel | URLs |
|---|---|---|---|---|
| 2.22.x (CAST) | 4.2 | 3.12 | `{% catshtm_crossmatch target %}` template tag | manual `include('tom_catshtm.urls')` |
| 3.x | 5.2 | 3.12, 3.13 | `target_detail_tabs` | `include_url_paths` |

See [ADR 0002](decisions/0002-support-tom-2-and-3.md).

## Operational considerations

- `catsHTM.set_locations` is process-global, and CAST runs mod_wsgi and gevent. `core` applies the locations once per process, idempotently, behind a lock.
- A single-target query is fast once its trixel is local. With the wao-data default, the first query in a region downloads about 2 MB of index plus about 20 MB of trixel, so requests need a timeout and a clear "downloading" message. Bulk enrichment uses `match_objects` from a management command, not from requests.
- Missing catalogs, unreachable servers and unreadable folders produce user-facing messages, never HTTP 500 errors.

## Related decisions

- [0001: Layered core and TOM layer](decisions/0001-layered-core-and-tom-layer.md)
- [0002: Support TOM 2.22 and 3.x](decisions/0002-support-tom-2-and-3.md)
- [0003: Degrees/arcsec at the boundary; `match_objects` as the query path](decisions/0003-units-and-query-path.md)
