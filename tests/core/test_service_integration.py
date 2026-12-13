"""The service against a real catsHTM catalog built in a temporary folder."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.conftest import SynthCatalog
from tom_catshtm.core import (
    CatalogNotFound,
    CatalogUnavailable,
    CatsHTMConfig,
    CatsHTMService,
)


def make_service(*locations: Path | str, radius: float = 30.0) -> CatsHTMService:
    return CatsHTMService(
        CatsHTMConfig(locations=tuple(str(loc) for loc in locations), catalogs={"SYNTH": radius})
    )


def test_cone_search_finds_sources_nearest_first(synth_catalog: SynthCatalog) -> None:
    service = make_service(synth_catalog.root)
    match = service.cone_search(*synth_catalog.center)

    assert [s.get("pgc") for s in match.sources] == [1.0, 2.0]
    assert match.n_within == 2
    assert match.radius_arcsec == 30.0
    assert match.sources[0].distance_arcsec == pytest.approx(0.0, abs=1e-6)
    assert match.sources[1].distance_arcsec == pytest.approx(10.0, abs=1e-3)


def test_larger_radius_includes_more(synth_catalog: SynthCatalog) -> None:
    match = make_service(synth_catalog.root).cone_search(*synth_catalog.center, radius_arcsec=60)
    assert [s.get("pgc") for s in match.sources] == [1.0, 2.0, 3.0]
    assert match.sources[2].distance_arcsec == pytest.approx(50.0, abs=1e-3)


def test_nearest_returns_degrees_and_columns(synth_catalog: SynthCatalog) -> None:
    near = make_service(synth_catalog.root).nearest(10.5 + 2 / 3600, 0.0)
    assert near is not None
    assert near.catalog == "SYNTH"
    assert (near.ra, near.dec) == pytest.approx(synth_catalog.center, abs=1e-9)
    assert near.distance_arcsec == pytest.approx(2.0, abs=1e-3)
    assert near.columns["ra"] == pytest.approx(10.5)
    assert near.get("z_helio") == pytest.approx(0.010)
    assert near.get("d_l") == pytest.approx(44.0)


def test_nan_becomes_none(synth_catalog: SynthCatalog) -> None:
    north = make_service(synth_catalog.root, radius=5).nearest(*synth_catalog.north_50)
    assert north is not None
    assert north.get("pgc") == 3.0
    assert north.columns["d_l"] is None
    assert north.get("d_l", "missing") == "missing"


def test_units_report_degrees_for_coordinates(synth_catalog: SynthCatalog) -> None:
    match = make_service(synth_catalog.root).cone_search(*synth_catalog.center)
    assert match.column_names == ("ra", "dec", "pgc", "z_helio", "d_l")
    assert match.units["ra"] == match.units["dec"] == "deg"
    assert match.units["d_l"] == "Mpc"


def test_nothing_within_radius(synth_catalog: SynthCatalog) -> None:
    service = make_service(synth_catalog.root)
    assert service.nearest(50.0, 50.0) is None
    match = service.cone_search(50.0, 50.0)
    assert match.sources == ()
    assert match.n_within == 0
    assert match.nearest is None


def test_match_many_keeps_input_order(synth_catalog: SynthCatalog) -> None:
    service = make_service(synth_catalog.root, radius=5)
    ra = [synth_catalog.north_50[0], 50.0, synth_catalog.center[0]]
    dec = [synth_catalog.north_50[1], 50.0, synth_catalog.center[1]]
    matches = service.match_many(ra, dec)["SYNTH"]

    assert len(matches) == 3
    assert [m.ra for m in matches] == ra
    first, empty, last = (m.nearest for m in matches)
    assert first is not None and first.get("pgc") == 3.0
    assert empty is None
    assert last is not None and last.get("pgc") == 1.0


def test_nearest_false_counts_every_source(synth_catalog: SynthCatalog) -> None:
    service = make_service(synth_catalog.root)
    nearest_only = service.match_many([10.5], [0.0], nearest=True)["SYNTH"][0]
    assert len(nearest_only.sources) == 1
    assert nearest_only.n_within == 2


def test_ra_wraps_around_zero(synth_catalog: SynthCatalog) -> None:
    near = make_service(synth_catalog.root, radius=5).nearest(1.0 / 3600, 0.0)
    assert near is not None
    assert near.get("pgc") == 4.0
    assert near.distance_arcsec == pytest.approx(2.0, abs=1e-3)


def test_results_are_json_serializable(synth_catalog: SynthCatalog) -> None:
    match = make_service(synth_catalog.root, radius=60).cone_search(*synth_catalog.center)
    data = json.loads(json.dumps(match.to_dict()))
    assert data["n_within"] == 3
    assert data["sources"][2]["columns"]["d_l"] is None


def test_later_location_is_used_when_earlier_lacks_catalog(
    synth_catalog: SynthCatalog, tmp_path: Path
) -> None:
    near = make_service(tmp_path, synth_catalog.root).nearest(*synth_catalog.center)
    assert near is not None and near.get("pgc") == 1.0


def test_missing_catalog(tmp_path: Path) -> None:
    with pytest.raises(CatalogNotFound, match="'SYNTH' was not found"):
        make_service(tmp_path).nearest(10.0, 0.0)


def test_missing_folder_is_unavailable(tmp_path: Path) -> None:
    with pytest.raises(CatalogUnavailable, match="not a folder"):
        make_service(tmp_path / "not-mounted").nearest(10.0, 0.0)
