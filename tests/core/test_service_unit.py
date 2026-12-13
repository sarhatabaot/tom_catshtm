"""Service behavior with catsHTM replaced by fakes: validation, errors, location state."""

from __future__ import annotations

import math
from typing import Any

import catsHTM
import numpy as np
import pytest

from tom_catshtm.core import (
    CatalogNotFound,
    CatalogUnavailable,
    CatsHTMConfig,
    CatsHTMService,
    ConfigurationError,
    InvalidQuery,
)


class FakeCatsHTM:
    """Records calls to ``set_locations`` and ``match_objects``."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.set_calls: list[tuple[list[str], str]] = []
        self.match_calls: list[dict[str, Any]] = []
        self.set_error: BaseException | None = None
        self.match_error: BaseException | None = None
        monkeypatch.setattr(catsHTM, "set_locations", self.set_locations)
        monkeypatch.setattr(catsHTM, "match_objects", self.match_objects)

    def set_locations(self, locations: list[str], *, cache_dir: str = "~/.cache/catsHTM") -> None:
        if not locations:  # the autouse reset fixture, not the code under test
            return
        self.set_calls.append((locations, cache_dir))
        if self.set_error is not None:
            raise self.set_error

    def match_objects(self, ra: Any, dec: Any, catalogs: str, radius: float, **kw: Any) -> Any:
        self.match_calls.append(
            {"ra": ra, "dec": dec, "catalogs": catalogs, "radius": radius, **kw}
        )
        if self.match_error is not None:
            raise self.match_error
        dtype = np.dtype(
            [
                ("object", np.int64),
                ("dist", np.float64),
                ("n_within", np.int64),
                ("ra", np.float64),
                ("dec", np.float64),
                ("pgc", np.float64),
            ],
            metadata={"units": {"ra": "rad", "dec": "rad", "pgc": " "}},
        )
        return {catalogs: np.empty(0, dtype=dtype)}


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeCatsHTM:
    return FakeCatsHTM(monkeypatch)


@pytest.fixture
def service() -> CatsHTMService:
    return CatsHTMService(CatsHTMConfig(catalogs={"GLADEplus": 30, "WISE": 3}))


@pytest.mark.parametrize(
    ("ra", "dec", "message"),
    [
        (-1.0, 0.0, "ra must be"),
        (360.5, 0.0, "ra must be"),
        (10.0, 90.5, "dec must be"),
        (10.0, -91.0, "dec must be"),
        (math.nan, 0.0, "finite"),
        (10.0, math.inf, "finite"),
        ("ten", 0.0, "numbers"),
    ],
)
def test_invalid_positions_are_rejected_before_catshtm(
    fake: FakeCatsHTM, service: CatsHTMService, ra: Any, dec: Any, message: str
) -> None:
    with pytest.raises(InvalidQuery, match=message):
        service.nearest(ra, dec)
    assert fake.match_calls == []


def test_mismatched_lengths(fake: FakeCatsHTM, service: CatsHTMService) -> None:
    with pytest.raises(InvalidQuery, match="as long"):
        service.match_many([1.0, 2.0], [1.0])


@pytest.mark.parametrize(
    ("radius", "message"),
    [
        (0, "positive"),
        (-5, "positive"),
        (math.nan, "positive"),
        (True, "number"),
        (7200, "exceeds"),
    ],
)
def test_invalid_radius(
    fake: FakeCatsHTM, service: CatsHTMService, radius: Any, message: str
) -> None:
    with pytest.raises(InvalidQuery, match=message):
        service.cone_search(10.0, 0.0, radius_arcsec=radius)
    assert fake.match_calls == []


def test_invalid_catalog_name(fake: FakeCatsHTM, service: CatsHTMService) -> None:
    with pytest.raises(InvalidQuery, match="not a valid catalog name"):
        service.nearest(10.0, 0.0, catalog="../../etc")
    assert fake.match_calls == []


def test_unconfigured_catalog_needs_a_radius(fake: FakeCatsHTM, service: CatsHTMService) -> None:
    with pytest.raises(InvalidQuery, match="no default radius"):
        service.nearest(10.0, 0.0, catalog="GAIADR3")
    service.nearest(10.0, 0.0, catalog="GAIADR3", radius_arcsec=2)
    assert fake.match_calls[-1]["radius"] == 2.0


def test_defaults_catalog_and_radius_and_units(fake: FakeCatsHTM, service: CatsHTMService) -> None:
    assert service.nearest(10.0, 0.0) is None
    call = fake.match_calls[-1]
    assert call["catalogs"] == "GLADEplus"
    assert call["radius"] == 30.0
    assert call["coord_units"] == "deg"
    assert call["nearest"] is True
    assert call["verify_tls"] is True


def test_radius_mapping_falls_back_to_config(fake: FakeCatsHTM, service: CatsHTMService) -> None:
    service.match_many([1.0], [1.0], ["GLADEplus", "WISE"], {"GLADEplus": 60})
    assert [(c["catalogs"], c["radius"]) for c in fake.match_calls] == [
        ("GLADEplus", 60.0),
        ("WISE", 3.0),
    ]


def test_duplicate_catalogs_are_queried_once(fake: FakeCatsHTM, service: CatsHTMService) -> None:
    result = service.match_many([1.0], [1.0], ["WISE", "WISE"])
    assert list(result) == ["WISE"]
    assert len(fake.match_calls) == 1


def test_empty_catalog_list(fake: FakeCatsHTM, service: CatsHTMService) -> None:
    with pytest.raises(InvalidQuery, match="no catalogs"):
        service.match_many([1.0], [1.0], [])


def test_no_positions_means_no_query(fake: FakeCatsHTM, service: CatsHTMService) -> None:
    assert service.match_many([], [], "GLADEplus") == {"GLADEplus": []}
    assert fake.match_calls == []
    assert fake.set_calls == []


def test_locations_are_applied_once_per_config(fake: FakeCatsHTM) -> None:
    first = CatsHTMService(CatsHTMConfig(locations=("/a",), cache_dir="/c"))
    first.nearest(1.0, 1.0)
    first.nearest(2.0, 2.0)
    CatsHTMService(CatsHTMConfig(locations=("/a",), cache_dir="/c")).nearest(3.0, 3.0)
    assert fake.set_calls == [(["/a"], "/c")]

    CatsHTMService(CatsHTMConfig(locations=("/b",), cache_dir="/c")).nearest(1.0, 1.0)
    assert fake.set_calls[-1] == (["/b"], "/c")
    assert len(fake.set_calls) == 2


def test_unavailable_location_is_retried(fake: FakeCatsHTM, service: CatsHTMService) -> None:
    fake.set_error = FileNotFoundError("catsHTM: location /mnt/euclid is not a folder")
    with pytest.raises(CatalogUnavailable, match="not a folder"):
        service.nearest(1.0, 1.0)
    assert fake.match_calls == []

    fake.set_error = None  # the mount is back
    service.nearest(1.0, 1.0)
    assert len(fake.set_calls) == 2
    assert len(fake.match_calls) == 1


def test_invalid_location_is_a_configuration_error(fake: FakeCatsHTM) -> None:
    fake.set_error = ValueError("catsHTM: 'ftp://x' is not a folder or an http(s):// address")
    with pytest.raises(ConfigurationError, match="LOCATIONS"):
        CatsHTMService(CatsHTMConfig(locations=("ftp://x",))).nearest(1.0, 1.0)


@pytest.mark.parametrize(
    ("error", "expected", "message"),
    [
        (
            FileNotFoundError("catsHTM: no catalog 'GLADEplus' in any of the locations: /x"),
            CatalogNotFound,
            "was not found in",
        ),
        (FileNotFoundError("trixel file missing"), CatalogUnavailable, "unavailable"),
        (RuntimeError("catsHTM fetch failed after 6 attempts"), CatalogUnavailable, "could not"),
        (ConnectionError("reset by peer"), CatalogUnavailable, "could not be read"),
        (OSError("Unable to open file (truncated file)"), CatalogUnavailable, "could not"),
        (ValueError("catsHTM: something odd"), InvalidQuery, "rejected"),
    ],
)
def test_catshtm_errors_are_translated(
    fake: FakeCatsHTM,
    service: CatsHTMService,
    error: BaseException,
    expected: type[Exception],
    message: str,
) -> None:
    fake.match_error = error
    with pytest.raises(expected, match=message) as info:
        service.nearest(1.0, 1.0)
    assert info.value.__cause__ is error


def test_unexpected_errors_are_not_swallowed(fake: FakeCatsHTM, service: CatsHTMService) -> None:
    fake.match_error = KeyError("bug")
    with pytest.raises(KeyError):
        service.nearest(1.0, 1.0)
