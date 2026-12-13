# tom_catshtm

A [TOM Toolkit](https://tom-toolkit.readthedocs.io/) plugin for cone searches and cross-matching of TOM targets against **catsHTM** HDF5/HTM catalogs, using [catsHTM-py](https://github.com/sarhatabaot/catsHTM).

> **Status: pre-alpha.** The core query service and the Django app (M1–M2) work on TOM 2.22 and 3.x. TOM 3.x integration points, enrichment and a release are next; see [docs/roadmap.md](docs/roadmap.md).

## Features

- A **catsHTM panel** for target pages, loaded with HTMX: `{% catshtm_crossmatch target %}`.
- A **cone-search page** and **results endpoints** that return HTMX partials or JSON.
- **Background queries** with django-tasks (TOM 3.x), dramatiq (TOM 2.x), Celery or any queue, or synchronously. See [docs/background-tasks.md](docs/background-tasks.md).
- A **Django-free Python API**, `tom_catshtm.core`, for your own code.
- Planned: TOM 3.x target tab and DataService, GLADEplus host-galaxy enrichment, and a bulk cross-match command.

## Compatibility

| tomtoolkit | Django | Python |
|---|---|---|
| 2.22.x | 4.2 | 3.12 |
| 3.x | 5.2 | 3.12, 3.13 |

## Installation

```sh
uv add tom-catshtm        # or: pip install tom-catshtm  (not yet on PyPI)
```

```python
# settings.py
INSTALLED_APPS = [..., "tom_catshtm"]

CATSHTM = {
    "CATALOGS": {"GLADEplus": 30},  # catalogs to offer, with default radius in arcsec
}
```

```python
# urls.py (TOM 2.x; TOM 3.x will add this automatically from M3)
urlpatterns += [path("catshtm/", include("tom_catshtm.urls"))]
```

```django
{# templates/tom_targets/target_detail.html #}
{% load catshtm_tags %}
{% catshtm_crossmatch object %}
```

By default, catalogs come from the [wao-data](https://wao-data.org/catsHTM/) server. Only the files a query needs are downloaded, and they're cached in `~/.cache/catsHTM`; set `CACHE_DIR` to cache them elsewhere. If you have your own copy of the catalogs, list it first:

```python
CATSHTM = {
    "LOCATIONS": ["/data/catsHTM", "https://wao-data.org/catsHTM"],  # in order of preference
    "CATALOGS": {"GLADEplus": 30},
}
```

Every setting, with its default:

| Key | Default | Meaning |
|---|---|---|
| `LOCATIONS` | `["https://wao-data.org/catsHTM"]` | folders and servers, in order of preference |
| `CACHE_DIR` | `"~/.cache/catsHTM"` | where downloaded catalog files go |
| `CATALOGS` | `{"GLADEplus": 30}` | catalogs to offer, with default radii (arcsec); the first is the default |
| `VERIFY_TLS` | `True` | check server certificates |
| `MAX_RADIUS_ARCSEC` | `3600` | largest radius a user may request |
| `TASK_BACKEND` | `"auto"` | `auto`, `sync`, `django_tasks`, `dramatiq`, or a dotted path |
| `RESULTS_CACHE` | `"default"` | Django cache alias shared by web and worker processes |
| `RESULT_TTL` / `ERROR_TTL` / `PENDING_TTL` | `86400` / `60` / `900` | seconds to keep results, errors and pending markers |
| `POLL_INTERVAL` | `2` | seconds between HTMX polls while pending |

`manage.py check` reports invalid settings.

## Using it from code

```python
from tom_catshtm.core import CatsHTMService

host = CatsHTMService().nearest(197.448776, -23.383831, "GLADEplus", 30)
host.get("pgc"), host.get("z_helio"), host.get("d_l")  # 45657, 0.00968, 41.0 (Mpc)
```

More: [docs/htmx.md](docs/htmx.md) (HTMX examples) and [docs/background-tasks.md](docs/background-tasks.md).

## Credit

If you publish results that use catsHTM catalogs, cite the catalogs you used and Soumagnac & Ofek (2018), as described in the [catsHTM README](https://github.com/sarhatabaot/catsHTM#credit).

## Development

See [docs/development.md](docs/development.md) and [AGENTS.md](AGENTS.md).

## License

MIT. See [LICENSE](LICENSE). tomtoolkit is GPL-3.0 and catsHTM-py is Apache-2.0; this plugin depends on both but bundles neither.
