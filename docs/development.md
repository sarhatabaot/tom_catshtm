# Development

## Prerequisites

- [uv](https://docs.astral.sh/uv/).
- Python 3.12 or 3.13 (`requires-python = ">=3.12,<3.14"`). `.python-version` pins 3.12, the only version that both TOM lines support.

## Setup

```sh
uv sync
```

The lockfile resolves against the newest allowed TOM (tomtoolkit 3.2.x, Django 5.2).

## Quality checks

```sh
uv run ruff check .
uv run ruff format --check .
uv run basedpyright
uv run pytest
```

For dependency or packaging changes, also run `uv lock --check` and `uv build`.

## Testing against TOM 2.22 (CAST's version)

The lockfile covers TOM 3.x. To run the suite against CAST's stack, use a throwaway environment:

```sh
uv run --isolated --python 3.12 --with 'tomtoolkit==2.22.1' --with-editable . \
    --with pytest --with pytest-django pytest
```

The CI matrix runs both.

## Test settings and data

- `tests/settings.py` is the Django settings module (`DJANGO_SETTINGS_MODULE` is set in `pyproject.toml`). It boots TOM 3.x from `tom_common.default_settings`, or TOM 2.22 from that version's template app list, with `ROOT_URLCONF = tests.urls` and no observation facilities.
- `tests/conftest.py` builds the synthetic catalog and resets catsHTM, plugin settings and the cache between tests. `tests/web/conftest.py` adds `catshtm_settings`, `set_catshtm(...)`, users and a permissioned target.
- Type checking uses `django-types` (stubs only) with BasedPyright.
- Integration tests build a small catsHTM catalog in `tmp_path` with `catsHTM.create_catalog`, with no network and no mount.
- `e2e` tests read real catalog data and only run when enabled: `CATSHTM_E2E=1` uses the wao-data default (needs network), and `CATSHTM_E2E_DIR=/path` uses a local copy (for example the euclid mount).

## Environment variables

- `CATSHTM_E2E`: set to `1` to run e2e tests against wao-data.
- `CATSHTM_E2E_DIR`: path to a local catsHTM catalog root, for e2e tests (implies `CATSHTM_E2E`).
- `CATSHTM_E2E_CACHE_DIR`: where e2e downloads are cached (default `~/.cache/catsHTM`).

## Release

Publish `tom-catshtm` to PyPI with `uv build` and `uv publish` (from M5 onward). Pushing and publishing need the maintainer's approval.
