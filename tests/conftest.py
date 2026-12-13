"""Shared fixtures: a small real catsHTM catalog with known sources, and clean state."""

from __future__ import annotations

import math
import warnings
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import catsHTM
import numpy as np
import pytest

from tom_catshtm.core import service as service_module

CATALOG = "SYNTH"
COLUMNS = ["ra", "dec", "pgc", "z_helio", "d_l"]


@dataclass(frozen=True)
class SynthCatalog:
    """A catalog built by ``catsHTM.create_catalog`` in a temporary folder."""

    root: Path  # the location: holds SYNTH/
    name: str
    # Known sources (deg), all with pgc ids:
    center: tuple[float, float]  # pgc 1, exactly at the query position
    east_10: tuple[float, float]  # pgc 2, 10 arcsec east of center
    north_50: tuple[float, float]  # pgc 3, 50 arcsec north of center, d_l missing (NaN)
    near_zero: tuple[float, float]  # pgc 4, just below RA 360, for wrap-around
    no_pgc: tuple[float, float]  # no pgc (NaN), z 0.05, d_l 220, far from the others


def _arcsec(value: float) -> float:
    return value / 3600.0


@pytest.fixture(scope="session")
def synth_catalog(tmp_path_factory: pytest.TempPathFactory) -> SynthCatalog:
    root = tmp_path_factory.mktemp("catalogs")
    center = (10.5, 0.0)
    east_10 = (10.5 + _arcsec(10.0), 0.0)
    north_50 = (10.5, _arcsec(50.0))
    near_zero = (360.0 - _arcsec(1.0), 0.0)
    no_pgc = (50.0, 20.0)
    known = np.array(
        [
            [*center, 1, 0.010, 44.0],
            [*east_10, 2, 0.020, 88.0],
            [*north_50, 3, 0.030, math.nan],
            [*near_zero, 4, 0.040, 176.0],
            [*no_pgc, math.nan, 0.050, 220.0],
        ]
    )
    rng = np.random.default_rng(42)
    n = 500  # background far from every query position
    background = np.column_stack(
        [
            rng.uniform(180.0, 190.0, n),
            rng.uniform(-10.0, 10.0, n),
            np.arange(100, 100 + n),
            rng.uniform(0.0, 0.1, n),
            rng.uniform(10.0, 500.0, n),
        ]
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # catsHTM warns that SYNTH isn't a registered catalog
        catsHTM.create_catalog(
            np.vstack([known, background]),
            CATALOG,
            root,
            coord_units="deg",
            column_names=COLUMNS,
            column_units=["deg", "deg", "", "", "Mpc"],
        )
    return SynthCatalog(root, CATALOG, center, east_10, north_50, near_zero, no_pgc)


@pytest.fixture(autouse=True)
def _reset_catshtm_locations() -> Iterator[None]:
    """Each test starts and ends with no catsHTM locations applied."""
    service_module._reset_locations()
    yield
    service_module._reset_locations()


@pytest.fixture(autouse=True)
def _clean_plugin_state() -> Iterator[None]:
    """Fresh plugin settings, backend resolution and results cache for every test."""
    from django.core.cache import caches

    from tom_catshtm import backends, conf

    conf.get_settings.cache_clear()
    backends.resolve.cache_clear()
    caches["default"].clear()
    yield
    conf.get_settings.cache_clear()
    backends.resolve.cache_clear()
    caches["default"].clear()
