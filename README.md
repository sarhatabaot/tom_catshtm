# tom_catshtm

A [TOM Toolkit](https://tom-toolkit.readthedocs.io/) plugin for cone searches and cross-matching of TOM targets against **catsHTM** HDF5/HTM catalogs, using [catsHTM-py](https://github.com/sarhatabaot/catsHTM).

> **Status: pre-alpha (M0 scaffolding).** The features below are planned; see [docs/roadmap.md](docs/roadmap.md).

## Planned features

- A catsHTM cross-match panel on the target detail page (a tab on TOM 3.x, a template tag on TOM 2.x).
- A cone-search page and a DataService for creating targets from catalog sources (TOM 3.x).
- GLADEplus host-galaxy association (name, luminosity distance, redshift) saved to target extras.
- A `catshtm_crossmatch` management command for bulk enrichment.
- A Django-free Python API (`tom_catshtm.core`) for use in your own TOM code.

## Compatibility

| tomtoolkit | Django | Python |
|---|---|---|
| 2.22.x | 4.2 | 3.12 |
| 3.x | 5.2 | 3.12, 3.13 |

## Installation (planned)

```sh
uv add tom-catshtm        # or: pip install tom-catshtm
```

```python
# settings.py
INSTALLED_APPS = [..., "tom_catshtm"]

CATSHTM = {
    "CATALOGS": {"GLADEplus": 30},  # catalogs to offer, with default radius in arcsec
}
```

By default, catalogs come from the [wao-data](https://wao-data.org/catsHTM/) server. Only the files a query needs are downloaded, and they're cached in `~/.cache/catsHTM`; set `CACHE_DIR` to cache them elsewhere. If you have your own copy of the catalogs, list it first:

```python
CATSHTM = {
    "LOCATIONS": ["/data/catsHTM", "https://wao-data.org/catsHTM"],  # in order of preference
    "CATALOGS": {"GLADEplus": 30},
}
```

## Credit

If you publish results that use catsHTM catalogs, cite the catalogs you used and Soumagnac & Ofek (2018), as described in the [catsHTM README](https://github.com/sarhatabaot/catsHTM#credit).

## Development

See [docs/development.md](docs/development.md) and [AGENTS.md](AGENTS.md).

## License

MIT. See [LICENSE](LICENSE). tomtoolkit is GPL-3.0 and catsHTM-py is Apache-2.0; this plugin depends on both but bundles neither.
