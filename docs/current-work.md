# Current work and handoffs

This is the **live** record of meaningful active work, not a permanent history. Resolve completed entries and preserve lasting outcomes in the devlog, roadmap, architecture, or ADRs.

For substantial parallel development, use separate files in `docs/current-work/` instead of competing edits to this file. Do not assume a stale entry is abandoned.

## Active tasks

### Task: M3: TOM 3.x integration points

- **Status:** Planned
- **Owner:** Next agent or contributor
- **Branch/worktree:** `main` (branch per milestone recommended)
- **Scope:** `apps.py`, `dataservice.py`, `harvester.py`, `templates/tom_catshtm/partials/`, `tests/web/`
- **Plan:**
  1. `target_detail_tabs()`: a "catsHTM" tab whose partial reuses `crossmatch_panel.html` (context through a templatetag path, `crossmatch_panel_context`).
  2. `include_url_paths()`: mount `tom_catshtm.urls` at `catshtm/` on 3.x. Check how this interacts with a TOM that also includes the URLs manually, and with the test URLconf.
  3. `nav_items()`: a "catsHTM" link to the cone-search page.
  4. `data_services()`: `CatsHTMDataService` (form: RA/Dec/radius/catalog; `query_service`, `query_targets`, `to_target`, `build_query_parameters_from_target`), reading `CATSHTM`. Check how TOM 3.x's DataService views call these before building.
  5. `harvester_classes()` and `TOM_HARVESTER_CLASSES` on 2.x: `CatsHTMHarvester`, with the term "ra dec [radius]" → nearest source → Target.
  6. Consider an `/api/` JSON route (`api_urls`) so API clients get real 403s.
  7. Tests on 3.x for each integration point; on 2.x, check that they are inert.
- **Blockers:** none.
- **Next step:** read TOM 3.2.1's `tom_dataservices` views and forms (how `query_service` results are rendered and turned into targets).
