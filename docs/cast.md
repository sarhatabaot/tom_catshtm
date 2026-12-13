# Using tom_catshtm in CAST

This guide is for CAST maintainers. It shows how to add tom_catshtm to [CAST](https://github.com/erezimm/CAST) (tomtoolkit 2.22.1, Django 4.2, Python 3.12), read GLADEplus from the euclid mount, and replace `candidates/gal_association.associate_galaxy` and its in-memory `GLADE_for_CAST.csv`.

It was checked against CAST's `main` branch as of 2026-12-13. The plugin resolves with CAST's `requirements.txt` without changing any pin (numpy 1.26.4, scipy 1.14.1, astropy 5.3.4, Django 4.2.17). It adds `catshtm-py`, `h5py`, `hdf5storage` and `tqdm`.

## 1. Install

Add to `requirements.txt`:

```text
tom-catshtm==0.1.0
```

Until 0.1.0 is on PyPI, install from the repository instead: `tom-catshtm @ git+https://github.com/sarhatabaot/tom_catshtm@main`.

## 2. Settings

```python
# settings.py
INSTALLED_APPS = [
    ...,
    "tom_catshtm",
]

CATSHTM = {
    # The folder on the euclid mount that holds GLADEplus/ (and any other catsHTM catalogs).
    # Nothing is downloaded when the catalog is found here.
    "LOCATIONS": ["/path/to/euclid/catsHTM"],
    "CATALOGS": {"GLADEplus": 30},
    # Queries on a local mount take milliseconds, so run them in the web process.
    "TASK_BACKEND": "sync",
}
```

- **LOCATIONS:** only the mount. That way an unmounted path fails loudly instead of quietly downloading from wao-data. To fall back to wao-data, add `"https://wao-data.org/catsHTM"` after the mount, and set `CACHE_DIR` to a folder the web and worker users can write to.
- **TASK_BACKEND:** CAST has django-dramatiq installed. Use `"dramatiq"` only if a dramatiq worker runs for CAST. If you do, check that `CACHES["default"]` is shared between the web server and the worker (TOM's default file-based cache is shared on one machine). `"auto"` never chooses dramatiq on TOM 2.x.
- **Host galaxies:** the default is the nearest GLADEplus galaxy within 30″, which is what `associate_galaxy` does now. If `GLADE_for_CAST.csv` was filtered to galaxies with a distance, add `"HOST_GALAXY": {"REQUIRE_DISTANCE": True}` to keep the same behavior.

Run `python manage.py check`. It reports any mistake in `CATSHTM`.

## 3. Replace `associate_galaxy`

`tom_catshtm.enrich.associate_galaxy(ra, dec, radius=None)` has the same return value as CAST's function: `(name, d_L in Mpc, redshift)`, or `(None, None, None)` when no galaxy is within the radius. In `candidates/utils.py`:

```diff
-from .gal_association import associate_galaxy
+from tom_catshtm.core import CatsHTMPluginError
+from tom_catshtm.enrich import associate_galaxy
```

Catalog problems (an unmounted path or a missing catalog) raise `CatsHTMPluginError`, much as a missing CSV raised before. `process_json_file` calls `associate_galaxy` twice. The call for a new candidate is already inside `try`. The call for an **existing** candidate (`if not existing_candidate.host_galaxy:`) is not, so a catalog problem there would stop the import. Wrap it:

```python
if not existing_candidate.host_galaxy:
    try:
        gal_name, dist_Mpc, z = associate_galaxy(existing_candidate.ra, existing_candidate.dec)
    except CatsHTMPluginError:
        logger.exception("Host association failed for candidate %s", existing_candidate.pk)
        gal_name = None
    if gal_name:
        ...
```

`candidates/gal_association.py` and `data/catalogs/GLADE_for_CAST.csv` can then be removed.

### What changes

- **Names:** hosts are named by PGC number (`PGC 45657`). A galaxy without one is named by position (`GLADEplus J130947.71-232301.8`). catsHTM's GLADEplus doesn't hold the GWGC/HyperLEDA/2MASS/wiseX/SDSS text names; they'll be added separately. Both forms fit `Candidate.host_galaxy` (`max_length=100`).
- **Distance and redshift:** the same GLADE+ `d_L` and `z_helio` values as before.
- **Memory and startup:** no pandas table in memory. Each lookup reads only the HTM cells around the position.

Example (AT 2017gfo):

```python
>>> associate_galaxy(197.450374, -23.381495)
('PGC 45657', 41.00982, 0.00968)
```

## 4. Fill in existing candidates (optional)

This fills in candidates that have no host yet, 500 positions per catsHTM query, and leaves names already set from the CSV alone. Run it in `python manage.py shell`:

```python
from django.db.models import Q

from candidates.models import Candidate
from tom_catshtm.conf import get_service, get_settings
from tom_catshtm.core import find_hosts

todo = list(
    Candidate.objects.filter(Q(host_galaxy__isnull=True) | Q(host_galaxy=""))
    .only("pk", "ra", "dec")
    .order_by("pk")
)
service, profile = get_service(), get_settings().host
for start in range(0, len(todo), 500):
    batch = todo[start : start + 500]
    hosts = find_hosts(service, [c.ra for c in batch], [c.dec for c in batch], profile)
    for candidate, host in zip(batch, hosts, strict=True):
        if host is not None:
            candidate.host_galaxy, candidate.dist_Mpc, candidate.redshift = host.as_tuple()
            candidate.save(update_fields=["host_galaxy", "dist_Mpc", "redshift"])
```

`manage.py catshtm_hosts` does the same for TOM targets (as `host_*` extras), not for CAST's `Candidate` model.

## 5. catsHTM in CAST's pages

- **URLs:** TOM 2.22 adds the plugin's URLs itself (`/catshtm/`, `/api/catshtm/...`), so `urls.py` needs no change. Don't also `include("tom_catshtm.urls")`.
- **Navbar:** CAST's `templates/tom_common/navbar_content.html` has `{% navbar_app_addons %}` inside an HTML comment. Django still renders it, so the link ends up hidden inside the comment. Either uncomment that line (this also shows other apps' links), or add the link by hand:

  ```django
  <li class="nav-item {% if request.resolver_match.namespace == 'tom_catshtm' %}active{% endif %}">
      <a class="nav-link" href="{% url 'tom_catshtm:cone-search' %}">catsHTM</a>
  </li>
  ```

- **Candidate page:** candidates aren't TOM targets, so use a results slot by position (CAST's `base.html` already loads htmx). In `templates/candidates/candidate_detail.html`:

  ```django
  <div hx-get="{% url 'tom_catshtm:cone-results' %}?ra={{ candidate.ra }}&dec={{ candidate.dec }}&catalog=GLADEplus"
       hx-trigger="load" hx-swap="innerHTML">
    Loading GLADEplus…
  </div>
  ```

- **Target page:** `{% load catshtm_tags %}{% catshtm_crossmatch object %}` in `templates/tom_targets/target_detail.html`.

See [htmx.md](htmx.md) for more patterns.

## 6. Check it

```sh
python manage.py check
python manage.py shell -c "from tom_catshtm.enrich import associate_galaxy; print(associate_galaxy(197.450374, -23.381495))"
```

The second command should print `('PGC 45657', 41.00982, 0.00968)`. If it reports that GLADEplus "was not found", `LOCATIONS` doesn't point at the folder that contains `GLADEplus/`.
