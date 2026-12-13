"""Opt-in tests against real GLADEplus data.

``CATSHTM_E2E=1`` queries the default location (wao-data; downloads about 22 MB into the
catsHTM cache on first run). ``CATSHTM_E2E_DIR=/path`` queries a local copy instead, such
as the euclid mount. ``CATSHTM_E2E_CACHE_DIR`` overrides where downloads are cached.
"""

from __future__ import annotations

import os

import pytest

from tom_catshtm.core import CatsHTMConfig, CatsHTMService

pytestmark = pytest.mark.e2e

_DIR = os.environ.get("CATSHTM_E2E_DIR")
_ENABLED = bool(_DIR) or os.environ.get("CATSHTM_E2E") == "1"

# NGC 4993, host galaxy of GW170817 / AT 2017gfo (z ~ 0.0098, ~40 Mpc).
NGC4993 = (197.448776, -23.383831)


@pytest.fixture
def service() -> CatsHTMService:
    if not _ENABLED:
        pytest.skip("set CATSHTM_E2E=1 or CATSHTM_E2E_DIR to run e2e tests")
    cache_dir = os.environ.get("CATSHTM_E2E_CACHE_DIR", "~/.cache/catsHTM")
    if _DIR:
        config = CatsHTMConfig(locations=(_DIR,), cache_dir=cache_dir)
    else:
        config = CatsHTMConfig(cache_dir=cache_dir)
    return CatsHTMService(config)


def test_gladeplus_finds_ngc4993(service: CatsHTMService) -> None:
    host = service.nearest(*NGC4993, catalog="GLADEplus", radius_arcsec=30)
    assert host is not None
    assert host.distance_arcsec < 10
    assert host.get("pgc") == 45657
    assert 0.007 < host.get("z_helio") < 0.013
    assert 30 < host.get("d_l") < 50


def test_gladeplus_host_of_gw170817(service: CatsHTMService) -> None:
    from tom_catshtm.core import GLADEPLUS, find_host

    # AT 2017gfo, about 10″ from the centre of NGC 4993
    host = find_host(service, 197.450374, -23.381495, GLADEPLUS)
    assert host is not None
    assert host.name == "PGC 45657"
    assert host.separation_arcsec < 15
    _name, d_l, z = host.as_tuple()
    assert d_l is not None and 30 < d_l < 50
    assert z is not None and 0.007 < z < 0.013
    assert host.distance_flag is not None
