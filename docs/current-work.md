# Current work and handoffs

This is the **live** record of meaningful active work, not a permanent history. Resolve completed entries and preserve lasting outcomes in the devlog, roadmap, architecture, or ADRs.

For substantial parallel development, use separate files in `docs/current-work/` instead of competing edits to this file. Do not assume a stale entry is abandoned.

## Active tasks

### Task: M4: GLADEplus host-galaxy enrichment

- **Status:** Planned
- **Owner:** Next agent or contributor
- **Branch/worktree:** `main` (branch per milestone recommended)
- **Scope:** `core/` (an enrichment profile), `enrich.py`, `management/commands/catshtm_crossmatch.py`, `tests/`
- **Plan:**
  1. Read CAST's `candidates/gal_association.associate_galaxy`: what it returns (name, d_L, z), its radius and its rule for picking a host, so the profile can replace it.
  2. `core`: a GLADEplus host profile on top of `match_many(nearest=True)`, giving `HostGalaxy(pgc, z_helio, d_l_mpc, dist_flag, distance_arcsec)`. Decide on a selection rule beyond "nearest" (for example, require `d_l`); write an ADR if it differs from CAST.
  3. `enrich.py`: write the profile as TargetExtras (keys such as `GLADEplus.pgc`, the same convention as the DataService), idempotent and in one transaction per target.
  4. `manage.py catshtm_crossmatch [--catalog] [--radius] [--targets pks|--all] [--dry-run]`: bulk, batched through `match_many`; never from requests.
  5. Optionally, a `target_detail_buttons` entry or a POST endpoint to enrich one target from the panel.
  6. Tests on the synthetic catalog (add `dist_flag`, NaN `d_l` cases); an e2e check on NGC 4993.
- **Blockers:** text IDs (GWGC, HyperLEDA, 2MASS) are not in catsHTM-py 0.6.0's GLADEplus registry (see roadmap risks); use PGC unless the registry names more columns upstream.
- **Next step:** read CAST's `gal_association.py` and the places it's called from.
