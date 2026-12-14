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

## Testing against TOM 2.x (CAST's versions)

The lockfile covers TOM 3.x. To run the suite against TOM 2.x, use a throwaway environment. TOM 2.22.1 is the oldest supported version and what CAST `main` runs:

```sh
uv run --isolated --python 3.12 --with 'tomtoolkit==2.22.1' --with-editable . \
    --with pytest --with pytest-django pytest
```

CAST's `docker-minimal` branch runs TOM 2.31.2. The `test-cast-docker-pins` job in `.github/workflows/ci.yml` lists its other pins (from that branch's `app/uv.lock`). CI runs all of these.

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

Pushing, tagging and publishing need the maintainer's approval.

Releases are published by `.github/workflows/release.yml`, using PyPI trusted publishing (no tokens). Set this up once: on PyPI and TestPyPI, add a trusted publisher for `sarhatabaot/tom_catshtm` with workflow `release.yml` and environment `pypi` (or `testpypi`), and create those environments in the GitHub repository settings.

1. Set `version` in `pyproject.toml` (then `uv lock`), and move the `Unreleased` entry in `CHANGELOG.md` to the version and date.
2. Run every check above, plus `uv build` and `uvx twine check --strict dist/*`. Also run the suite against the built wheel with CAST's pins: the `test-cast-docker-pins` (CAST `docker-minimal`, TOM 2.31.2) and `test-cast-pins` (CAST `main`, TOM 2.22.1) CI jobs, with `--with dist/*.whl` instead of `--with-editable .`.
3. Optionally, a dry run: start the Release workflow by hand (Actions → Release → Run workflow), which publishes to TestPyPI. Then try `pip install -i https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ tom-catshtm`.
4. Tag and push: `git tag v0.1.0 && git push origin v0.1.0`. The workflow checks that the tag matches the version, builds, and publishes to PyPI.
