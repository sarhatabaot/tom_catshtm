# Rules: catsHTM core

**Applies to:** `src/tom_catshtm/core/` and any code that calls `catsHTM`.

- `tom_catshtm.core` must **never import Django**. It is usable from plain scripts and from CAST's own code.
- **Units:** the public API takes and returns **degrees** for coordinates and **arcsec** for radii and distances. `catsHTM.cone_search` takes **radians**; convert in exactly one place. Always pass `coord_units="deg"` explicitly to `match_objects`.
- Prefer `catsHTM.match_objects` (catshtm-py ≥ 0.6) as the query path, for single and bulk queries alike.
- `catsHTM.set_locations` is **process-global**. Apply the configured locations once, idempotently, behind a lock. Never call it per request with different values.
- The default deployment (CAST) reads a **local catalog mount** (euclid). Network fetching (`fetch`, `mirror_root`) is opt-in configuration, never the default.
- Wrap catsHTM, h5py and OS errors in `tom_catshtm.core.errors` types, with actionable messages (catalog name, location searched).
- Tests: unit tests may mock catsHTM. Integration tests build a small real catalog in `tmp_path` with `catsHTM.create_catalog`. Tests that read the real mount use the `e2e` marker and `CATSHTM_E2E_DIR`.
- When publishing results, keep catalog credit in mind (see the catsHTM README "Credit" section). The UI should link to it.
