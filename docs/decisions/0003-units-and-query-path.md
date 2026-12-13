# ADR 0003: Degrees and arcsec at the boundary; `match_objects` as the query path

- Status: Accepted
- Date: 2026-12-13

## Context
`catsHTM.cone_search` takes radians for RA/Dec and arcsec for the radius, and returns RA/Dec in radians. TOM stores degrees. Unit mix-ups give silently wrong matches. catshtm-py 0.6 added `match_objects(..., coord_units=...)`, which returns the same sources as `cone_search` plus `dist` and `n_within`, and handles many objects efficiently.

## Decision
Every public function in `tom_catshtm` takes and returns degrees and arcsec. All queries go through `match_objects` with an explicit `coord_units="deg"`. If `cone_search` is ever needed, conversions happen in one private helper.

## Alternatives considered
Wrapping `cone_search` per target: duplicates distance computation and is slow in bulk.

## Consequences
Requires `catshtm-py>=0.6.0`. Single-target and bulk queries share one code path.
