# ADR 0002: Support tomtoolkit 2.22 and 3.x

- Status: Accepted
- Date: 2026-12-13

## Context
CAST, the first consumer, runs tomtoolkit 2.22.1 (Django 4.2). The current tomtoolkit is 3.2.1 (Django 5.2), which adds `target_detail_tabs` and `tom_dataservices`. catshtm-py needs Python ≥ 3.12, and tomtoolkit 2.22 needs < 3.13.

## Decision
Depend on `tomtoolkit>=2.22.1,<4` with `requires-python = ">=3.12,<3.14"`. Use 3.x integration points where they exist. Every feature also gets a 2.x path: a template tag for the target panel, and the REST API or cone-search page for the DataService. Code that only works on 3.x (the DataService) is imported lazily. CI tests both lines.

## Alternatives considered
- TOM 3.x only: simpler, but useless to CAST until it upgrades.
- TOM 2.x only: blocks other TOMs and the DataService UI.

## Consequences
On TOM 2.x, Python must be 3.12 exactly. Two CI lines, and some duplicated wiring docs. Support for 2.x can be dropped once CAST upgrades.

Update (M3): TOM 2.22 already reads `include_url_paths`, `nav_items` (as template paths) and `harvester_classes`, so 2.x needs no manual URL include. TOM 2.22's `Raise403Middleware` also redirects 403s under `/api/`, so API clients there see a login redirect instead of a 403.

Update (2026-12-14): CAST's `docker-minimal` branch moves to tomtoolkit 2.31.2. TOM 2.27 already switched `nav_items` to dicts and added `target_detail_tabs`, so the plugin now picks the `nav_items` format by (major, minor) version instead of by major version. Template paths on 2.27+ made every page that renders `{% navbar_app_addons %}` fail with `AttributeError`. CI tests 2.22.1, CAST's `main` pins, CAST `docker-minimal`'s pins (2.31.2) and 3.x.
