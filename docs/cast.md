# Using tom_catshtm in CAST

This guide is for CAST maintainers. It covers CAST's `docker-minimal` branch (on [sarhatabaot/CAST](https://github.com/sarhatabaot/CAST/tree/docker-minimal)), which is about to be deployed and merged into [erezimm/CAST](https://github.com/erezimm/CAST). That branch runs tomtoolkit 2.31.2, Django 4.2 and Python 3.12 in a Wolfi image, with django-tasks and a `db_worker` container. The older `main` branch (TOM 2.22.1, `requirements.txt`) is covered [at the end](#cast-main-before-docker-minimal).

It was checked against `docker-minimal` at commit `7c37d87` on 2026-12-14:

- Adding the plugin to `app/pyproject.toml` changes no version in `app/uv.lock`. It adds `catshtm-py`, `hdf5storage` and `tom-catshtm`; `h5py` and `tqdm` are already locked.
- The plugin's test suite passes with the lock's versions (tomtoolkit 2.31.2, Django 4.2.29, numpy 2.1.3, scipy 1.17.1, astropy 6.1.7, django-tasks 0.6.1, h5py 3.16.0) on Python 3.12 and 3.13. CI runs it as the `test-cast-docker-pins` job.
- **Use tom-catshtm 0.1.0 or later.** Earlier commits gave TOM 2.27+ navbar items in the 2.22 format, which made every page that renders `{% navbar_app_addons %}` fail. CAST's navbar renders it, even though it sits inside an HTML comment.

## What the plugin adds, and what CAST already has

`docker-minimal` already finds host galaxies in the catsHTM copy of GLADE+ (commit `20497ed`). `candidates/gal_association.py` reads the HTM index and trixel files with h5py, names galaxies from a SQLite lookup (`build_glade_names`), and labels photometric redshifts. `backfill_host_galaxies` fills in old candidates.

The plugin adds what CAST doesn't have:

- a cone-search page (`/catshtm/`) and a REST API (`/api/catshtm/...`) over every catsHTM catalog on the mount, not only GLADE+;
- a GLADE+ (or any catalog) results panel on candidate and target pages, loaded with HTMX;
- a "catsHTM" tab on target pages, and catsHTM as a TOM catalog harvester.

Host association can stay as it is. [Section 5](#5-optional-host-lookup-through-the-plugin) shows how to move CAST's lookup onto the plugin, if you'd rather keep one catsHTM reader.

## 1. Install

```sh
cd app
uv add tom-catshtm
```

Until 0.1.0 is on PyPI: `uv add "tom-catshtm @ git+https://github.com/sarhatabaot/tom_catshtm@main"`.

## 2. Mount the catalogs where catsHTM-py looks for them

catsHTM-py looks for a catalog in a folder named after its directory: `<location>/GLADEplus/` for GLADE+. On euclid, GLADE+ is at `catsHTM/GLADE/plus/` (wao-data's layout, and `GLADE_PLUS_DIR`'s default). So a location of `/catshtm` reports that GLADEplus "was not found". Mount that folder a second time, under the name catsHTM-py expects. In `compose.yaml`, for `web`:

```yaml
    volumes:
      - /mnt/euclid/catsHTM:/catshtm:ro
      - /mnt/euclid/catsHTM/GLADE/plus:/catshtm-plugin/GLADEplus:ro
```

Other catalogs (`WISE`, `GAIA/DRE3`, ...) are found under `/catshtm` if euclid keeps them in catsHTM's usual folders.

CAST's own reader opens the HDF5 files with `locking=False`; catsHTM-py uses HDF5's default. If the mount doesn't support file locks (HDF5 then fails with "unable to lock file"), add to `web`:

```yaml
    environment:
      HDF5_USE_FILE_LOCKING: "FALSE"
```

The `worker` container doesn't mount the catalogs, which is why the next section keeps queries in the web process.

## 3. Settings

In `app/tom_settings/settings.py`:

```python
INSTALLED_APPS = [
    ...,
    "tom_catshtm",
]

CATSHTM = {
    # Only the mount: if it's missing, queries fail instead of downloading from wao-data.
    "LOCATIONS": ["/catshtm-plugin", "/catshtm"],
    "CATALOGS": {"GLADEplus": 30},
    # Queries on the mount take milliseconds. The worker has no mount, and runs ATLAS
    # forced photometry one task at a time, so don't queue them there.
    "TASK_BACKEND": "sync",
}
```

- **TASK_BACKEND:** the default, `"auto"`, picks django-tasks because CAST installs it. In production that queues cone searches behind forced photometry, on a worker that can't read the catalogs. Keep `"sync"`.
- **Host galaxies:** the plugin's default (the nearest GLADE+ galaxy within 30″, with or without a distance) is what `gal_association` does. It only matters for the plugin's own host commands and section 5.

`uv run manage.py check` reports any mistake in `CATSHTM`.

## 4. catsHTM in CAST's pages

- **URLs:** TOM adds the plugin's URLs itself (`/catshtm/`, `/api/catshtm/...`). Don't also `include("tom_catshtm.urls")` in `tom_settings/urls.py`.
- **Navbar:** `app/templates/tom_common/navbar_content.html` has `<!-- {% navbar_app_addons %} -->`. Django renders the tag anyway, so the plugin's link is there but hidden inside the comment. Either uncomment it (this also shows other apps' links), or add the link by hand:

  ```django
  <li class="nav-item {% if request.resolver_match.namespace == 'tom_catshtm' %}active{% endif %}">
      <a class="nav-link" href="{% url 'tom_catshtm:cone-search' %}">catsHTM</a>
  </li>
  ```

- **Candidate page:** candidates aren't TOM targets, so add a results slot by position (CAST's `base.html` already loads htmx). In `app/candidates/templates/candidates/partials/_candidate_details.html`, or wherever it fits:

  ```django
  <div hx-get="{% url 'tom_catshtm:cone-results' %}?ra={{ candidate.ra }}&dec={{ candidate.dec }}&catalog=GLADEplus"
       hx-trigger="load" hx-swap="innerHTML">
    Loading GLADEplus…
  </div>
  ```

- **Target page:** TOM 2.31 shows apps' tabs, but CAST's `app/templates/tom_targets/target_detail.html` replaces TOM's and leaves them out. Add TOM's two tags back: `{% include_app_tabs %}` after the last `<li>` of `<ul id="tabs">`, and `{% include_app_tab_divs %}` after the last `tab-pane` of `<div class="tab-content">`. Both come from `targets_extras`, which that template already loads. Or place the panel yourself: `{% load catshtm_tags %}{% catshtm_crossmatch object %}`.

See [htmx.md](htmx.md) for more patterns.

## 5. Optional: host lookup through the plugin

To keep one catsHTM reader, `gal_association.find_nearest_galaxy` can ask the plugin instead of reading trixels itself. GLADE+'s own row number, which the names lookup is keyed on, is catalog column 2. catsHTM-py names it `col2`; NaN becomes `None`.

```python
from tom_catshtm.conf import get_service


def associate_galaxy(ra, dec, radius=30.0) -> HostGalaxy | None:
    galaxy = get_service().nearest(ra, dec, "GLADEplus", radius)
    if galaxy is None:
        logger.info("No galaxy within %s arcsec of RA %s, Dec %s", radius, ra, dec)
        return None
    flag = galaxy.get("dist_flag", DIST_FLAG_NONE)
    redshift = galaxy.get("z_helio") if flag != DIST_FLAG_NONE else None
    return HostGalaxy(
        name=_galaxy_name(int(galaxy.get("col2")), galaxy.get("pgc")),
        distance_mpc=galaxy.get("d_l"),
        redshift=redshift,
        redshift_photometric=None if redshift is None else flag == DIST_FLAG_PHOTOMETRIC,
    )
```

`_galaxy_name` then takes the GLADE number and PGC number instead of a catalog row. For AT 2017gfo this gives GLADE+ 1151336 / PGC 45657, d_L 41.00982 Mpc and z 0.00968 (spectroscopic), the same as CAST's reader.

What else changes:

- A catalog that can't be read raises `tom_catshtm.core.CatsHTMPluginError`, not `OSError` or `KeyError`. `try_associate_host_galaxy` catches any exception already. `backfill_host_galaxies` catches `(OSError, KeyError)` and needs `CatsHTMPluginError` added.
- `GLADE_PLUS_DIR` and the trixel code go. `test_gal_association.py` builds its own minimal catalog tree, so its tests would need a catalog made with catsHTM-py's `create_catalog` (as this plugin's tests do).

For many positions at once (as in `backfill_host_galaxies`), `tom_catshtm.core.find_hosts(get_service(), ras, decs)` looks them all up in one catsHTM query.

## 6. Check it

```sh
docker compose exec web uv run manage.py check
docker compose exec web uv run manage.py shell -c "from tom_catshtm.conf import get_service; print(get_service().nearest(197.450374, -23.381495, 'GLADEplus', 30).get('pgc'))"
```

The second command should print `45657.0`. If it reports that GLADEplus "was not found", the `GLADEplus` mount from section 2 is missing or `LOCATIONS` doesn't list it.

## CAST `main` (before docker-minimal)

`main` runs tomtoolkit 2.22.1 from `requirements.txt` and loads `GLADE_for_CAST.csv` into pandas. There, the plugin is a drop-in for the CSV lookup: `tom_catshtm.enrich.associate_galaxy(ra, dec, radius=None)` returns the same `(name, d_L in Mpc, redshift)` tuple, or `(None, None, None)`. Names are `PGC <n>`, or a J-name for galaxies without a PGC number. CAST's `requirements.txt` resolves with the plugin unchanged, and CI tests those pins as `test-cast-pins`. On `main`, the call to `associate_galaxy` for an existing candidate in `process_json_file` isn't inside `try`, so a catalog error there would stop the import; docker-minimal fixed that.
