# tom_catshtm

A [TOM Toolkit](https://tom-toolkit.readthedocs.io/) plugin for cone searches and cross-matching of TOM targets against **catsHTM** HDF5/HTM catalogs, using [catsHTM-py](https://github.com/sarhatabaot/catsHTM).

> **Status: pre-alpha.** The core query service, the Django app, the TOM integration points and host-galaxy enrichment (M1–M4) work on TOM 2.22+ and 3.x. A release is next; see [docs/roadmap.md](https://github.com/sarhatabaot/tom_catshtm/blob/main/docs/roadmap.md).

## Features

- A **catsHTM tab** on target pages (TOM 2.27+ and 3.x), or a panel you place yourself on any TOM: `{% catshtm_crossmatch target %}`. Both load with HTMX.
- A **cone-search page**, linked from the navbar, and **results endpoints** that return HTMX partials or JSON.
- A **REST API** on TOM's `/api/`: `/api/catshtm/cone/` and `/api/catshtm/targets/<pk>/`.
- A **DataService** (TOM 3.x): search a catalog from TOM's DataService pages and create targets with the catalog columns as extras.
- A **harvester** for TOM's catalog search (`tom_catalogs`): the nearest source to `RA Dec [radius]` becomes a target.
- **Background queries** with django-tasks (TOM 3.x), dramatiq (TOM 2.x), Celery or any queue, or synchronously. See [docs/background-tasks.md](https://github.com/sarhatabaot/tom_catshtm/blob/main/docs/background-tasks.md).
- A **Django-free Python API**, `tom_catshtm.core`, for your own code.
- **Host galaxies** from GLADEplus: `associate_galaxy(ra, dec)` → `(name, d_L, z)`, or `host_*` extras on targets with `manage.py catshtm_hosts`.
- **Bulk cross-matching**: `manage.py catshtm_crossmatch` stores each target's nearest source of a catalog as extras.

## Compatibility

| tomtoolkit | Django | Python |
|---|---|---|
| 2.22 to 2.26 | 4.2 | 3.12 |
| 2.27 and later 2.x (tested: 2.31) | 4.2 | 3.12, 3.13 |
| 3.x | 5.2 | 3.12, 3.13 |

## Installation

```sh
uv add tom-catshtm        # or: pip install tom-catshtm
```

```python
# settings.py
INSTALLED_APPS = [..., "tom_catshtm"]

CATSHTM = {
    "CATALOGS": {"GLADEplus": 30},  # catalogs to offer, with default radius in arcsec
}
```

That's all on TOM 3.x: the plugin adds its URLs (`/catshtm/`, `/api/catshtm/…`), a navbar link, a "catsHTM" tab on target pages, and the DataService. On TOM 2.22 it adds the URLs, the navbar link and the harvester; put the panel on target pages yourself:

```django
{# templates/tom_targets/target_detail.html #}
{% load catshtm_tags %}
{% catshtm_crossmatch object %}
```

Don't also `include("tom_catshtm.urls")` in your `urls.py`: TOM includes it through the app's `include_url_paths` on both 2.22 and 3.x.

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
| `HOST_GALAXY` | GLADEplus, 30″ | host-galaxy profile: `CATALOG`, `RADIUS`, `REQUIRE_DISTANCE`, and the `ID_COLUMN`/`ID_PREFIX`/`REDSHIFT_COLUMN`/`DISTANCE_COLUMN`/`FLAG_COLUMN` it reads |

`manage.py check` reports invalid settings.

## Using it from code

```python
from tom_catshtm.core import CatsHTMService

host = CatsHTMService().nearest(197.448776, -23.383831, "GLADEplus", 30)
host.get("pgc"), host.get("z_helio"), host.get("d_l")  # 45657, 0.00968, 41.0 (Mpc)
```

More: [docs/htmx.md](https://github.com/sarhatabaot/tom_catshtm/blob/main/docs/htmx.md) (HTMX examples) and [docs/background-tasks.md](https://github.com/sarhatabaot/tom_catshtm/blob/main/docs/background-tasks.md).

## Host galaxies

```python
from tom_catshtm.enrich import associate_galaxy, find_host

# ('PGC 45657', 41.00982, 0.00968), or (None, None, None) if there's no galaxy
associate_galaxy(197.450374, -23.381495)

host = find_host(197.450374, -23.381495, radius_arcsec=30, require_distance=True)
host.name, host.separation_arcsec, host.distance_flag  # 'PGC 45657', 9.93, 3
```

The host is the nearest GLADEplus galaxy within 30″ (`HOST_GALAXY["RADIUS"]`). With `REQUIRE_DISTANCE`, it's the nearest one that has a luminosity distance. A galaxy is named by its PGC number, or by position (`GLADEplus J…`) if it has none; catsHTM's GLADEplus has no GWGC/HyperLEDA/2MASS text names. Catalog problems raise `tom_catshtm.core.CatsHTMPluginError`. `associate_galaxy` has the same arguments and return value as CAST's `candidates.gal_association.associate_galaxy`.

For TOM targets, store hosts as extras (`host_galaxy`, `host_id`, `host_redshift`, `host_distance_mpc`, `host_distance_flag`, `host_separation_arcsec`, `host_catalog`):

```sh
python manage.py catshtm_hosts --all                 # targets without host_galaxy
python manage.py catshtm_hosts 12 15 --overwrite -v 2
python manage.py catshtm_crossmatch --all --catalog GLADEplus --radius 10   # GLADEplus.* extras
```

Both commands query in batches (`--batch-size`, 500 positions per catsHTM query), skip targets that already have values unless `--overwrite`, and accept `--dry-run`. Without the plugin's web pages, the same is available in Python: `tom_catshtm.enrich.write_host_extras` and `write_source_extras`.

## Using it from TOM

- **REST API** (TOM's token or session authentication):

  ```sh
  curl -H "Authorization: Token …" 'https://tom.example/api/catshtm/cone/?ra=197.448776&dec=-23.383831'
  curl -H "Authorization: Token …" 'https://tom.example/api/catshtm/targets/42/?catalog=GLADEplus'
  ```

  Status codes: 200 done, 202 pending (ask again), 400 invalid, 403 forbidden, 404 no such target or catalog, 503 unavailable. Without `catalog`, the first of `CATALOGS` is used. On TOM 2.22, TOM redirects a refused request to the login page instead of returning 401/403.
- **DataService** (TOM 3.x): *Data Services → catsHTM*. Results are named like `GLADEplus J130947.71-232301.8`; creating a target from one stores the catalog's named columns as extras such as `GLADEplus.pgc`.
- **Harvester** (TOM's *Create target → Catalog search*, `tom_catalogs`): choose *catsHTM* and enter `197.448776 -23.383831`, `13:09:47.7 -23:23:01.8 30` or `GLADEplus: 197.448776, -23.383831, 10`. TOM 3.x doesn't install `tom_catalogs` by default. If your TOM sets `TOM_HARVESTER_CLASSES`, add `"tom_catshtm.harvester.CatsHTMHarvester"` to it.


## CAST

[docs/cast.md](https://github.com/sarhatabaot/tom_catshtm/blob/main/docs/cast.md) shows how to set up the plugin in CAST (its `docker-minimal` branch, TOM 2.31, and the older `main`).

## Credit

If you publish results that use catsHTM catalogs, cite the catalogs you used and Soumagnac & Ofek (2018), as described in the [catsHTM README](https://github.com/sarhatabaot/catsHTM#credit).

## Development

See [docs/development.md](https://github.com/sarhatabaot/tom_catshtm/blob/main/docs/development.md) and [AGENTS.md](https://github.com/sarhatabaot/tom_catshtm/blob/main/AGENTS.md).

## License

MIT. See [LICENSE](https://github.com/sarhatabaot/tom_catshtm/blob/main/LICENSE). tomtoolkit is GPL-3.0 and catsHTM-py is Apache-2.0; this plugin depends on both but bundles neither.
