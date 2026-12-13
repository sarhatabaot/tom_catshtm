"""Host-galaxy association and source names, on the synthetic catalog."""

from __future__ import annotations

from dataclasses import replace

import pytest

from tests.conftest import SynthCatalog
from tom_catshtm.core import (
    GLADEPLUS,
    CatsHTMConfig,
    CatsHTMService,
    ConfigurationError,
    HostProfile,
    find_host,
    find_hosts,
    jname,
    source_name,
)

# The synthetic catalog has GLADEplus's pgc/z_helio/d_l columns but no dist_flag.
SYNTH = HostProfile(catalog="SYNTH", flag_column=None)


@pytest.fixture
def service(synth_catalog: SynthCatalog) -> CatsHTMService:
    return CatsHTMService(CatsHTMConfig(locations=(str(synth_catalog.root),)))


# --- names ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("ra", "dec", "name"),
    [
        (197.448776, -23.383831, "J130947.71-232301.8"),
        (10.5, 0.0, "J004200.00+000000.0"),
        (0.0, 89.99, "J000000.00+895924.0"),
        (0.0, -90.0, "J000000.00-900000.0"),
        (360.0, 0.0, "J000000.00+000000.0"),
        (-15.0, 0.0, "J230000.00+000000.0"),
        (15 * 59.9999 / 3600, 0.0, "J000100.00+000000.0"),  # seconds round up to a minute
        (359.99999999, 0.0, "J000000.00+000000.0"),  # rounds up to 24h, which wraps
        (0.0, 1 - 0.01 / 3600, "J000000.00+010000.0"),
        (0.0, -0.000001, "J000000.00+000000.0"),  # no "-0"
    ],
)
def test_jname(ra: float, dec: float, name: str) -> None:
    assert jname(ra, dec) == name


def test_jname_rejects_nan() -> None:
    with pytest.raises(ValueError):
        jname(float("nan"), 0.0)


def test_source_name() -> None:
    assert source_name("GLADEplus", 197.448776, -23.383831) == "GLADEplus J130947.71-232301.8"


# --- profiles ------------------------------------------------------------------------


def test_gladeplus_profile_matches_catshtm_column_names() -> None:
    assert (GLADEPLUS.catalog, GLADEPLUS.radius_arcsec) == ("GLADEplus", 30.0)
    assert (GLADEPLUS.id_column, GLADEPLUS.redshift_column, GLADEPLUS.distance_column) == (
        "pgc",
        "z_helio",
        "d_l",
    )
    assert GLADEPLUS.flag_column == "dist_flag"


def test_profile_from_mapping() -> None:
    profile = HostProfile.from_mapping(
        {"CATALOG": "SYNTH", "RADIUS": 12, "REQUIRE_DISTANCE": True, "FLAG_COLUMN": None}
    )
    assert profile == replace(SYNTH, radius_arcsec=12, require_distance=True)
    assert HostProfile.from_mapping(None) == GLADEPLUS
    assert HostProfile.from_mapping({}) == GLADEPLUS


@pytest.mark.parametrize(
    "mapping",
    [
        {"RADIUSS": 3},
        {"RADIUS": 0},
        {"RADIUS": "30"},
        {"RADIUS": True},
        {"CATALOG": "../etc"},
        {"REQUIRE_DISTANCE": "yes"},
        {"REQUIRE_DISTANCE": True, "DISTANCE_COLUMN": None},
        {"ID_COLUMN": ""},
        {"ID_PREFIX": None},
        ["CATALOG"],
    ],
)
def test_profile_rejects(mapping: object) -> None:
    with pytest.raises(ConfigurationError):
        HostProfile.from_mapping(mapping)  # pyright: ignore[reportArgumentType]


def test_with_options() -> None:
    assert GLADEPLUS.with_options() is GLADEPLUS
    changed = GLADEPLUS.with_options(radius_arcsec=5, require_distance=True)
    assert (changed.radius_arcsec, changed.require_distance) == (5, True)
    with pytest.raises(ConfigurationError):
        GLADEPLUS.with_options(radius_arcsec=-1)


# --- lookups -------------------------------------------------------------------------


def test_find_host(service: CatsHTMService, synth_catalog: SynthCatalog) -> None:
    host = find_host(service, *synth_catalog.center, SYNTH)
    assert host is not None
    assert (host.name, host.identifier, host.catalog) == ("PGC 1", 1, "SYNTH")
    assert (host.ra, host.dec) == pytest.approx(synth_catalog.center)
    assert host.separation_arcsec == pytest.approx(0.0, abs=1e-3)
    assert (host.redshift, host.distance_mpc, host.distance_flag) == (0.010, 44.0, None)
    assert host.as_tuple() == ("PGC 1", 44.0, 0.010)
    assert host.to_dict()["name"] == "PGC 1"


def test_nearest_galaxy_even_without_distance(
    service: CatsHTMService, synth_catalog: SynthCatalog
) -> None:
    host = find_host(service, *synth_catalog.north_50, SYNTH, radius_arcsec=60)
    assert host is not None and host.identifier == 3
    assert host.distance_mpc is None
    assert host.as_tuple() == ("PGC 3", None, 0.030)


def test_require_distance_skips_galaxies_without_one(
    service: CatsHTMService, synth_catalog: SynthCatalog
) -> None:
    profile = SYNTH.with_options(require_distance=True)
    host = find_host(service, *synth_catalog.north_50, profile, radius_arcsec=60)
    assert host is not None and host.identifier == 1  # 50″ away, but has d_L
    assert host.separation_arcsec == pytest.approx(50.0, abs=0.01)
    assert find_host(service, *synth_catalog.north_50, profile, radius_arcsec=5) is None


def test_galaxy_without_id_is_named_by_position(
    service: CatsHTMService, synth_catalog: SynthCatalog
) -> None:
    host = find_host(service, *synth_catalog.no_pgc, SYNTH)
    assert host is not None
    assert host.identifier is None
    assert host.name == "SYNTH J032000.00+200000.0"
    assert (host.redshift, host.distance_mpc) == (0.050, 220.0)


def test_nothing_within_radius(service: CatsHTMService) -> None:
    assert find_host(service, 100.0, 50.0, SYNTH) is None


def test_find_hosts_in_input_order(service: CatsHTMService, synth_catalog: SynthCatalog) -> None:
    positions = [synth_catalog.near_zero, (100.0, 50.0), synth_catalog.center]
    hosts = find_hosts(service, [p[0] for p in positions], [p[1] for p in positions], SYNTH)
    assert [host.identifier if host else None for host in hosts] == [4, None, 1]
    assert find_hosts(service, [], [], SYNTH) == []


def test_radius_is_capped_by_the_service(service: CatsHTMService) -> None:
    from tom_catshtm.core import InvalidQuery

    with pytest.raises(InvalidQuery, match="exceeds"):
        find_host(service, 10.5, 0.0, SYNTH, radius_arcsec=10_000)
