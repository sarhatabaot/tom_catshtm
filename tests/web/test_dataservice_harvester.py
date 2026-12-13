"""The TOM 3.x DataService and the tom_catalogs harvester."""

from __future__ import annotations

import importlib.util
from typing import Any

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.urls import reverse

from tests.conftest import SynthCatalog
from tom_catshtm.core import InvalidQuery
from tom_catshtm.harvester import CatsHTMHarvester, parse_term
from tom_catshtm.presenters import source_name

pytestmark = pytest.mark.usefixtures("catshtm_settings")


def dataservices_installed(settings: Any) -> bool:
    return "tom_dataservices" in settings.INSTALLED_APPS and (
        importlib.util.find_spec("tom_dataservices.forms") is not None
    )


@pytest.fixture
def needs_dataservices(settings: Any) -> None:
    if not dataservices_installed(settings):
        pytest.skip("DataServices are a TOM 3.x feature")


# --- naming ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("ra", "dec", "name"),
    [
        (197.448776, -23.383831, "GLADEplus J130947.71-232301.8"),
        (10.5, 0.0, "GLADEplus J004200.00+000000.0"),
        (0.0, 89.99, "GLADEplus J000000.00+895924.0"),
    ],
)
def test_source_name(ra: float, dec: float, name: str) -> None:
    assert source_name("GLADEplus", ra, dec) == name


# --- DataService (TOM 3.x) ------------------------------------------------------------


@pytest.mark.usefixtures("needs_dataservices")
def test_dataservice_is_registered() -> None:
    from tom_dataservices.dataservices import get_data_service_classes

    from tom_catshtm.dataservice import CatsHTMDataService

    assert get_data_service_classes()["catsHTM"] is CatsHTMDataService


@pytest.mark.usefixtures("needs_dataservices")
def test_dataservice_query_targets(synth_catalog: SynthCatalog) -> None:
    from tom_catshtm.dataservice import CatsHTMDataService

    service = CatsHTMDataService()
    params = service.build_query_parameters({"ra": 10.5, "dec": 0.0, "catalog": "SYNTH"})
    assert params == {"catalog": "SYNTH", "ra": 10.5, "dec": 0.0, "radius_arcsec": 30.0}
    rows = service.query_targets(params)
    assert [row["pgc"] for row in rows] == [1.0, 2.0]
    assert rows[0]["name"] == "SYNTH J004200.00+000000.0"
    assert rows[1]["distance_arcsec"] == pytest.approx(10.0, abs=1e-3)
    assert "col2" not in rows[0] and "dec" in rows[0]


@pytest.mark.usefixtures("needs_dataservices")
@pytest.mark.parametrize(
    "params", [{"ra": 500, "dec": 0}, {"ra": 1, "dec": 0, "catalog": "../x"}, {"dec": 0}]
)
def test_dataservice_invalid_parameters(params: dict[str, Any]) -> None:
    from tom_dataservices.dataservices import QueryServiceError

    from tom_catshtm.dataservice import CatsHTMDataService

    with pytest.raises(QueryServiceError):
        CatsHTMDataService().build_query_parameters(params)


@pytest.mark.usefixtures("needs_dataservices")
def test_dataservice_catalog_errors_become_query_service_errors(
    set_catshtm: Any, tmp_path: Any
) -> None:
    from tom_dataservices.dataservices import QueryServiceError

    from tom_catshtm.dataservice import CatsHTMDataService

    set_catshtm(LOCATIONS=[str(tmp_path)])
    service = CatsHTMDataService()
    with pytest.raises(QueryServiceError, match="was not found"):
        service.query_targets(service.build_query_parameters({"ra": 10.5, "dec": 0}))


@pytest.mark.django_db
@pytest.mark.usefixtures("needs_dataservices")
def test_dataservice_through_toms_pages(client: Client, user: User) -> None:
    """Query on TOM's DataService pages, then create a target from the first source."""
    from tom_targets.models import Target

    client.force_login(user)
    form_url = reverse("dataservices:create") + "?data_service=catsHTM"
    assert client.get(form_url).status_code == 200
    response = client.post(
        reverse("dataservices:create"),
        {"data_service": "catsHTM", "ra": 10.5, "dec": 0, "catalog": "SYNTH", "radius": ""},
    )
    assert response.status_code == 302
    page = client.get(reverse("dataservices:run")).content.decode()
    assert "SYNTH J004200.00+000000.0" in page

    response = client.post(
        reverse("dataservices:create-target"),
        {"query_id": "", "data_service": "catsHTM", "selected_results": ["0"]},
    )
    assert response.status_code == 302
    target = Target.objects.get(name="SYNTH J004200.00+000000.0")
    assert (target.ra, target.dec) == pytest.approx((10.5, 0.0))
    extras = {extra.key: extra.value for extra in target.targetextra_set.all()}
    assert float(extras["SYNTH.pgc"]) == 1.0
    assert float(extras["SYNTH.z_helio"]) == pytest.approx(0.010)


# --- harvester ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("term", "expected"),
    [
        ("197.448776 -23.383831", (None, 197.448776, -23.383831, None)),
        ("197.448776, -23.383831, 10", (None, 197.448776, -23.383831, 10.0)),
        ("GLADEplus: 10 20", ("GLADEplus", 10.0, 20.0, None)),
        ("13:09:47.7 -23:23:01.8 30", (None, 197.44875, -23.3838333, 30.0)),
        ("13h09m47.7s -23d23m01.8s", (None, 197.44875, -23.3838333, None)),
    ],
)
def test_parse_term(term: str, expected: tuple[Any, ...]) -> None:
    parsed = parse_term(term)
    assert parsed.catalog == expected[0]
    assert parsed.ra == pytest.approx(expected[1])
    assert parsed.dec == pytest.approx(expected[2])
    assert parsed.radius_arcsec == expected[3]


@pytest.mark.parametrize(
    "term", ["", "10", "1 2 3 4", "ten twenty", "10 20 thirty", "13:00:00 95:00:00"]
)
def test_parse_term_rejects(term: str) -> None:
    with pytest.raises(InvalidQuery):
        parse_term(term)


@pytest.mark.django_db
def test_harvester_finds_nearest(synth_catalog: SynthCatalog) -> None:
    harvester = CatsHTMHarvester()
    harvester.query("10.5005 0.0")
    target = harvester.to_target()
    assert target.name == "SYNTH J004200.00+000000.0"
    assert (target.ra, target.dec) == pytest.approx(synth_catalog.center)
    assert target.type == "SIDEREAL"


@pytest.mark.parametrize("term", ["50 50", "nonsense", "WISE: 10.5 0"])
def test_harvester_misses_are_missing_data(term: str) -> None:
    from tom_catalogs.harvester import MissingDataException

    harvester = CatsHTMHarvester()
    harvester.query(term)
    assert harvester.catalog_data == {}
    with pytest.raises(MissingDataException):
        harvester.to_target()


def test_harvester_keeps_the_reason() -> None:
    harvester = CatsHTMHarvester()
    harvester.query("WISE: 10.5 0")
    assert "not in CATSHTM" in (harvester.error or "")


def test_harvester_is_offered_by_tom_catalogs(settings: Any) -> None:
    if "tom_catalogs" not in settings.INSTALLED_APPS:
        pytest.skip("tom_catalogs is not installed by default on TOM 3.x")
    from tom_catalogs.harvester import get_service_classes

    assert get_service_classes()["catsHTM"] is CatsHTMHarvester
