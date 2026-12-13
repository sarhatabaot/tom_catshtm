# ADR 0001: Layered design, a Django-free core plus a thin TOM layer

- Status: Accepted
- Date: 2026-12-13

## Context
CAST needs catsHTM in several places: on target detail pages, during candidate ingestion (in management commands) and in utility code such as `associate_galaxy`. The TOM integration surface also differs between TOM 2.x and 3.x.

## Decision
`tom_catshtm.core` wraps catsHTM-py with no Django imports, using degree/arcsec inputs and typed results. The Django/TOM layer (views, template tags, integration points, DataService, harvester, management command) only calls `core`.

## Alternatives considered
- Calling catsHTM directly from views and the DataService: this duplicates the unit conversion and error handling, and leaves nothing that CAST's non-view code can reuse.
- A separate PyPI package for the core: premature, so one distribution with a clean internal boundary for now.

## Consequences
The core is unit-testable without Django and can be split out later. The cost is one extra indirection layer.
