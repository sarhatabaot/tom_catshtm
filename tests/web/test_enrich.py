"""Host galaxies and cross-matches written as TargetExtras, and the management commands."""

from __future__ import annotations

from collections.abc import Callable
from io import StringIO
from typing import Any

import pytest
from django.core.management import CommandError, call_command
from tom_targets.base_models import BaseTarget
from tom_targets.models import TargetExtra

from tests.conftest import SynthCatalog
from tests.web.conftest import make_target
from tom_catshtm import enrich
from tom_catshtm.conf import get_settings
from tom_catshtm.core import ConfigurationError, HostGalaxy
from tom_catshtm.enrich import Written

pytestmark = pytest.mark.django_db

SYNTH_HOSTS = {"CATALOG": "SYNTH", "FLAG_COLUMN": None}


@pytest.fixture(autouse=True)
def synth_hosts(set_catshtm: Callable[..., None]) -> None:
    set_catshtm(HOST_GALAXY=SYNTH_HOSTS)


def extras(target: BaseTarget) -> dict[str, str]:
    return dict(TargetExtra.objects.filter(target=target).values_list("key", "value"))


def run(command: str, *args: str) -> str:
    out = StringIO()
    call_command(command, *args, stdout=out, stderr=out)
    return out.getvalue()


# --- settings ------------------------------------------------------------------------


def test_host_setting(set_catshtm: Callable[..., None]) -> None:
    assert get_settings().host.catalog == "SYNTH"
    set_catshtm(HOST_GALAXY={"RADIUS": 0})
    with pytest.raises(ConfigurationError, match="radius"):
        get_settings()


def test_host_setting_defaults_to_gladeplus(
    catshtm_settings: dict[str, Any], settings: Any
) -> None:
    settings.CATSHTM = catshtm_settings  # without HOST_GALAXY
    assert get_settings().host.catalog == "GLADEplus"


def test_bad_host_setting_is_a_system_check_error(set_catshtm: Callable[..., None]) -> None:
    from tom_catshtm.checks import check_catshtm_settings

    set_catshtm(HOST_GALAXY={"CATALOGUE": "SYNTH"})
    assert [error.id for error in check_catshtm_settings()] == ["tom_catshtm.E001"]


# --- associate_galaxy ----------------------------------------------------------------


def test_associate_galaxy_has_casts_shape(synth_catalog: SynthCatalog) -> None:
    assert enrich.associate_galaxy(*synth_catalog.center) == ("PGC 1", 44.0, 0.010)
    assert enrich.associate_galaxy(100.0, 50.0) == (None, None, None)


def test_associate_galaxy_radius(synth_catalog: SynthCatalog) -> None:
    ra, dec = synth_catalog.north_50
    assert enrich.associate_galaxy(ra, dec + 20 / 3600, radius=10) == (None, None, None)
    assert enrich.associate_galaxy(ra, dec + 20 / 3600, radius=25)[0] == "PGC 3"


def test_find_host_overrides(synth_catalog: SynthCatalog) -> None:
    host = enrich.find_host(*synth_catalog.north_50, 60, require_distance=True)
    assert host is not None and host.identifier == 1


def test_associate_galaxy_raises_when_the_catalog_is_missing(
    set_catshtm: Callable[..., None],
) -> None:
    from tom_catshtm.core import CatalogNotFound

    set_catshtm(HOST_GALAXY={"CATALOG": "NOPE"})
    with pytest.raises(CatalogNotFound):
        enrich.associate_galaxy(10.5, 0.0)


# --- writers -------------------------------------------------------------------------


def _host(identifier: int | None = 1, distance: float | None = 44.0) -> HostGalaxy:
    return HostGalaxy(
        catalog="SYNTH",
        name=f"PGC {identifier}" if identifier else "SYNTH J004200.00+000000.0",
        identifier=identifier,
        ra=10.5,
        dec=0.0,
        separation_arcsec=0.25,
        redshift=0.01,
        distance_mpc=distance,
        distance_flag=None,
    )


def test_write_host_extras() -> None:
    target = make_target("t", 10.5, 0.0)
    assert enrich.write_host_extras(target, _host()) is Written.WRITTEN
    assert extras(target) == {
        "host_galaxy": "PGC 1",
        "host_catalog": "SYNTH",
        "host_id": "1",
        "host_redshift": "0.01",
        "host_distance_mpc": "44",
        "host_separation_arcsec": "0.25",
    }
    typed = TargetExtra.objects.get(target=target, key="host_distance_mpc")
    assert typed.float_value == 44.0  # TOM's typed value, filled in by save()


def test_write_host_extras_keeps_existing_unless_overwrite() -> None:
    target = make_target("t", 10.5, 0.0)
    TargetExtra.objects.create(target=target, key="host_galaxy", value="NGC 4993 (manual)")
    TargetExtra.objects.create(target=target, key="other", value="untouched")
    assert enrich.write_host_extras(target, _host()) is Written.KEPT
    assert extras(target)["host_galaxy"] == "NGC 4993 (manual)"

    assert enrich.write_host_extras(target, _host(7, None), overwrite=True) is Written.WRITTEN
    values = extras(target)
    assert values["host_galaxy"] == "PGC 7"
    assert "host_distance_mpc" not in values  # no stale value from before
    assert values["other"] == "untouched"

    assert enrich.write_host_extras(target, None, overwrite=True) is Written.CLEARED
    assert extras(target) == {"other": "untouched"}
    assert enrich.write_host_extras(target, None) is Written.NOT_FOUND


def test_write_source_extras(synth_catalog: SynthCatalog) -> None:
    from tom_catshtm.conf import get_service

    target = make_target("t", *synth_catalog.east_10)
    source = get_service().nearest(*synth_catalog.east_10, "SYNTH")
    assert enrich.write_source_extras(target, "SYNTH", source) is Written.WRITTEN
    values = extras(target)
    assert values["SYNTH.pgc"] == "2"
    assert values["SYNTH.d_l"] == "88"
    assert float(values["SYNTH.separation_arcsec"]) == pytest.approx(0.0, abs=1e-3)
    assert "SYNTH.ra" not in values
    assert enrich.write_source_extras(target, "SYNTH", None) is Written.KEPT
    assert enrich.write_source_extras(target, "SYNTH", None, overwrite=True) is Written.CLEARED
    assert extras(target) == {}


def test_source_extras_leave_out_missing_values(synth_catalog: SynthCatalog) -> None:
    from tom_catshtm.conf import get_service

    source = get_service().nearest(*synth_catalog.north_50, "SYNTH", 5)
    assert source is not None
    assert "SYNTH.d_l" not in enrich.source_extras(source)  # NaN in the catalog


# --- catshtm_hosts -------------------------------------------------------------------


@pytest.fixture
def targets(synth_catalog: SynthCatalog) -> dict[str, BaseTarget]:
    return {
        "center": make_target("center", *synth_catalog.center),
        "wrap": make_target("wrap", *synth_catalog.near_zero),
        "empty": make_target("empty", 100.0, 50.0),
        "no_pgc": make_target("no_pgc", *synth_catalog.no_pgc),
        "nowhere": make_target("nowhere", None, None),
    }


def test_hosts_command_all(targets: dict[str, BaseTarget]) -> None:
    output = run("catshtm_hosts", "--all", "--batch-size", "2")
    assert output.strip() == "written: 3, not found: 1, skipped (no RA/Dec): 1"
    assert extras(targets["center"])["host_galaxy"] == "PGC 1"
    assert extras(targets["wrap"])["host_id"] == "4"
    assert extras(targets["no_pgc"])["host_galaxy"] == "SYNTH J032000.00+200000.0"
    assert extras(targets["empty"]) == {}

    again = run("catshtm_hosts", "--all")
    assert again.strip() == "kept: 3, not found: 1, skipped (no RA/Dec): 1"


def test_hosts_command_overwrite_and_verbose(targets: dict[str, BaseTarget]) -> None:
    run("catshtm_hosts", str(targets["center"].pk))
    output = run(
        "catshtm_hosts", str(targets["center"].pk), "--overwrite", "--radius", "5", "-v", "2"
    )
    assert "center: written PGC 1 at 0.0″" in output
    assert output.strip().endswith("written: 1")


def test_hosts_command_dry_run(targets: dict[str, BaseTarget]) -> None:
    output = run("catshtm_hosts", "--all", "--dry-run")
    assert "would write: 3" in output and output.strip().endswith("(dry run)")
    assert not TargetExtra.objects.exists()


def test_hosts_command_require_distance(
    synth_catalog: SynthCatalog, set_catshtm: Callable[..., None]
) -> None:
    target = make_target("t", *synth_catalog.north_50)
    run("catshtm_hosts", str(target.pk), "--radius", "60", "--require-distance")
    assert extras(target)["host_id"] == "1"
    set_catshtm(HOST_GALAXY={**SYNTH_HOSTS, "REQUIRE_DISTANCE": True})
    run("catshtm_hosts", str(target.pk), "--radius", "60", "--no-require-distance", "--overwrite")
    assert extras(target)["host_id"] == "3"


def test_hosts_command_arguments(targets: dict[str, BaseTarget]) -> None:
    with pytest.raises(CommandError, match="ids or --all"):
        run("catshtm_hosts")
    with pytest.raises(CommandError, match="ids or --all"):
        run("catshtm_hosts", "--all", str(targets["center"].pk))
    with pytest.raises(CommandError, match="batch-size"):
        run("catshtm_hosts", "--all", "--batch-size", "0")
    with pytest.raises(CommandError, match="radius"):
        run("catshtm_hosts", "--all", "--radius", "-3")
    assert "No targets with ids [999999]" in run("catshtm_hosts", "999999")


def test_hosts_command_catalog_errors(
    targets: dict[str, BaseTarget], set_catshtm: Callable[..., None]
) -> None:
    set_catshtm(HOST_GALAXY={"CATALOG": "NOPE"})
    with pytest.raises(CommandError, match="was not found"):
        run("catshtm_hosts", "--all")


# --- catshtm_crossmatch --------------------------------------------------------------


def test_crossmatch_command(targets: dict[str, BaseTarget]) -> None:
    output = run("catshtm_crossmatch", "--all", "--catalog", "SYNTH")
    assert output.strip() == ("SYNTH within 30″: written: 3, not found: 1, skipped (no RA/Dec): 1")
    assert extras(targets["center"])["SYNTH.pgc"] == "1"
    assert "SYNTH.pgc" not in extras(targets["no_pgc"])
    assert extras(targets["no_pgc"])["SYNTH.z_helio"] == "0.05"
    assert "kept: 3" in run("catshtm_crossmatch", "--all")  # SYNTH is the default catalog


def test_crossmatch_command_errors(targets: dict[str, BaseTarget]) -> None:
    with pytest.raises(CommandError, match="not a valid catalog name"):
        run("catshtm_crossmatch", "--all", "--catalog", "../x")
    with pytest.raises(CommandError, match="exceeds"):
        run("catshtm_crossmatch", "--all", "--radius", "99999")
    with pytest.raises(CommandError, match="was not found"):
        run("catshtm_crossmatch", "--all", "--catalog", "NOPE", "--radius", "5")
