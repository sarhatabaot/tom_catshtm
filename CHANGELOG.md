# Changelog

All notable changes to tom-catshtm are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/). Before 1.0, minor versions may change the API.

## [0.1.0] - Unreleased

First release. Works with tomtoolkit 2.22 and later 2.x (Python 3.12; 2.27+ also 3.13) and 3.x (Python 3.12–3.13), and catshtm-py 0.6.

### Added

- `tom_catshtm.core`: Django-free cone searches, nearest-source lookups and batch matching (`CatsHTMService`), in degrees and arcsec, with errors translated into plugin exceptions. Catalogs come from wao-data by default, or from local folders listed in `CATSHTM["LOCATIONS"]`.
- One `CATSHTM` setting for everything, checked by `manage.py check`.
- Cone-search page, results and target endpoints returning HTMX partials (polling while pending) or JSON, and the `{% catshtm_crossmatch target %}` panel.
- Background queries through django-tasks, dramatiq, any queue (dotted path, e.g. Celery) or synchronously, with results shared through a Django cache.
- TOM integration: URLs and a navbar link on every supported TOM (in the format each version expects: template paths before 2.27, dicts from 2.27); a "catsHTM" target tab on TOM 2.27+; a catsHTM DataService on TOM 3.x; a `tom_catalogs` harvester.
- REST API: `/api/catshtm/cone/` and `/api/catshtm/targets/<pk>/`.
- Host galaxies from GLADEplus: `tom_catshtm.enrich.associate_galaxy` (CAST's `(name, d_L, z)` shape), `find_host`, and `host_*` target extras. Hosts are named by PGC number.
- Management commands `catshtm_hosts` and `catshtm_crossmatch`, batched, without overwriting by default.
- Guide for CAST: `docs/cast.md`, for its `docker-minimal` branch (TOM 2.31) and its older `main` (TOM 2.22).

[0.1.0]: https://github.com/sarhatabaot/tom_catshtm/releases/tag/v0.1.0
