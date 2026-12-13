# Current work and handoffs

This is the **live** record of meaningful active work, not a permanent history. Resolve completed entries and preserve lasting outcomes in the devlog, roadmap, architecture, or ADRs.

For substantial parallel development, use separate files in `docs/current-work/` instead of competing edits to this file. Do not assume a stale entry is abandoned.

## Active tasks

### Task: M2: Django app (TOM 2.22 and 3.x)

- **Status:** Planned
- **Owner:** Next agent or contributor
- **Branch/worktree:** `main` (branch per milestone recommended)
- **Scope:** `src/tom_catshtm/{settings,checks,views,urls}.py`, `templatetags/catshtm_tags.py`, `templates/tom_catshtm/`, `tests/settings.py`, `tests/web/`
- **Plan:**
  1. `settings.py`: `get_config()` / `get_service()` built from `settings.CATSHTM` through `CatsHTMConfig.from_mapping`, cached and reset on Django's `setting_changed` signal.
  2. A Django system check that reports an invalid `CATSHTM` at startup as a check error.
  3. `urls.py` (`app_name = "tom_catshtm"`): a cone-search page (RA/Dec/radius/catalog form, offering only the configured catalogs), and a target endpoint `target/<pk>/` returning the results partial (HTML) or JSON (`?format=json`).
  4. Views require login and respect TOM's target permissions (guardian). Check how 2.22 and 3.x differ here. `core` errors become messages in the partial, never 500s.
  5. `{% catshtm_crossmatch target %}` renders a panel that loads the partial with plain `fetch` (no htmx dependency). The markup must work under both Bootstrap 4 (TOM 2.x) and Bootstrap 5 (TOM 3.x).
  6. Test settings that load TOM's apps on both lines (3.x has `tom_common.default_settings`; 2.22 doesn't), with view and template-tag tests that use a fake service or the synthetic catalog fixture.
- **Blockers:** confirm that CAST runs Python 3.12.
- **Next step:** `settings.py` + system check, then test settings with the TOM apps.
