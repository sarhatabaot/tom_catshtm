# ADR 0005: Host-galaxy association from GLADEplus through catsHTM

- Status: Accepted
- Date: 2026-12-13

## Context
CAST's `candidates/gal_association.associate_galaxy(ra, dec, radius=30)` loads a GLADE CSV (`GLADE_for_CAST.csv`) into memory with pandas and returns `(name, d_L, z)` for the nearest galaxy within 30″. The name is the first text ID available among GWGC, HyperLEDA, 2MASS, wiseX and SDSS-DR16Q, as `"<id> (<catalog>)"`. CAST stores the result on its own `Candidate` model (`host_galaxy`, `dist_Mpc`, `redshift`), not on TOM targets. catsHTM's GLADEplus is numeric HDF5: catsHTM-py 0.6.0 names `pgc`, `z_helio`, `d_l` and `dist_flag`, and the text IDs aren't there.

## Decision
- `tom_catshtm.core.hosts`: a `HostProfile` (catalog, radius, column names, `require_distance`) with a GLADEplus default, and `find_host`/`find_hosts` returning `HostGalaxy` (name, PGC, position, separation, z, d_L, distance flag). The rule matches CAST's: **the nearest galaxy within the radius**. Optionally (`REQUIRE_DISTANCE`), it's the nearest galaxy that has a d_L.
- Names are `"PGC <number>"`, or a position-based `"GLADEplus J…"` when the galaxy has no PGC.
- `tom_catshtm.enrich.associate_galaxy` keeps CAST's signature and return shape, so CAST can switch with a one-line import change. For TOM targets, `host_*` TargetExtras are written by `write_host_extras` and the `catshtm_hosts` command.
- The profile is configurable (`CATSHTM["HOST_GALAXY"]`), so the column names can follow the catsHTM-py registry if it names more columns.

## Alternatives considered
- Keep CAST's text names: impossible from catsHTM's GLADEplus without a side table.
- A GLADEplus-only function with hard-coded columns: simpler, but untestable on the synthetic catalog and fragile if the registry changes.
- Write host values into CAST's `Candidate` model from the plugin: couples the plugin to CAST; CAST calls `associate_galaxy` itself instead.

## Consequences
Host names in CAST change from e.g. `"NGC4993 (HyperLEDA)"` to `"PGC 45657"`; d_L and z are the same GLADE+ values. Lookups read only the trixels around each position instead of holding the catalog in memory. If CAST's CSV was filtered (for example, to galaxies with a distance), `REQUIRE_DISTANCE: True` reproduces that.
