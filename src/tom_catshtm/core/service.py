"""Query catsHTM catalogs, in degrees and arcsec.

All queries go through :func:`catsHTM.match_objects` (ADR 0003). catsHTM keeps
process-wide state (its list of locations, index caches, and which servers lack a
catalog), so every catsHTM call made here runs under one process-wide lock, and the
configured locations are applied lazily, inside that lock, just before a query. This
means a TOM process runs one catsHTM query at a time. That is fine for single targets.
Bulk work belongs in a management command, where :meth:`CatsHTMService.match_many`
handles many positions in one call.
"""

from __future__ import annotations

import math
import threading
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from types import MappingProxyType
from typing import Any

import catsHTM
import numpy as np
import numpy.typing as npt

from .config import CatsHTMConfig, validate_catalog_name
from .errors import (
    CatalogNotFound,
    CatalogUnavailable,
    CatsHTMPluginError,
    ConfigurationError,
    InvalidQuery,
)
from .results import CatalogMatch, CatalogSource, clean_value

_FIXED_FIELDS = ("object", "dist", "n_within")

_lock = threading.RLock()
_applied_locations: tuple[tuple[str, ...], str] | None = None

RadiusArg = float | Mapping[str, float] | None


def _apply_locations(config: CatsHTMConfig) -> None:
    """Point catsHTM at ``config``'s locations, unless they are already applied.

    Must be called with ``_lock`` held. A failure leaves nothing marked as applied, so the
    next query tries again (for example once a mount is back).
    """
    global _applied_locations
    key = config.locations_key()
    if _applied_locations == key:
        return
    _applied_locations = None
    try:
        catsHTM.set_locations(list(config.locations), cache_dir=config.cache_dir)
    except ValueError as exc:
        raise ConfigurationError(f"invalid CATSHTM['LOCATIONS']: {exc}") from exc
    except OSError as exc:  # e.g. a local folder that isn't mounted
        raise CatalogUnavailable(f"a catalog location is unavailable: {exc}") from exc
    _applied_locations = key


def _reset_locations() -> None:
    """Forget the applied locations, and clear catsHTM's. For tests."""
    global _applied_locations
    with _lock:
        catsHTM.set_locations([])
        _applied_locations = None


@contextmanager
def _translate_errors(catalog: str, config: CatsHTMConfig) -> Iterator[None]:
    """Turn catsHTM, h5py and OS errors into :mod:`tom_catshtm.core.errors` types."""
    try:
        yield
    except CatsHTMPluginError:
        raise
    except FileNotFoundError as exc:
        if "no catalog" in str(exc):
            where = ", ".join(config.locations)
            raise CatalogNotFound(f"catalog {catalog!r} was not found in: {where}") from exc
        raise CatalogUnavailable(f"catalog {catalog!r} is unavailable: {exc}") from exc
    except ValueError as exc:
        raise InvalidQuery(f"catsHTM rejected the query on {catalog!r}: {exc}") from exc
    except (OSError, RuntimeError) as exc:  # downloads, changed server copies, h5py I/O
        raise CatalogUnavailable(f"catalog {catalog!r} could not be read: {exc}") from exc


def _positions(
    ra: float | Sequence[float] | npt.ArrayLike, dec: float | Sequence[float] | npt.ArrayLike
) -> tuple[npt.NDArray[np.float64], npt.NDArray[np.float64]]:
    try:
        ra_arr = np.atleast_1d(np.asarray(ra, dtype=np.float64))
        dec_arr = np.atleast_1d(np.asarray(dec, dtype=np.float64))
    except (TypeError, ValueError) as exc:
        raise InvalidQuery(f"ra and dec must be numbers in degrees: {exc}") from None
    if ra_arr.ndim != 1 or ra_arr.shape != dec_arr.shape:
        raise InvalidQuery(f"ra and dec must be as long: {ra_arr.shape} vs {dec_arr.shape}")
    if not (np.isfinite(ra_arr).all() and np.isfinite(dec_arr).all()):
        raise InvalidQuery("ra and dec must be finite numbers")
    if ((ra_arr < 0) | (ra_arr > 360)).any():
        raise InvalidQuery("ra must be in degrees, from 0 to 360")
    if (np.abs(dec_arr) > 90).any():
        raise InvalidQuery("dec must be in degrees, from -90 to +90")
    return ra_arr, dec_arr


def check_position(ra: Any, dec: Any) -> tuple[float, float]:
    """Validate one position in degrees and return it as floats; raise :class:`InvalidQuery`."""
    if isinstance(ra, bool) or isinstance(dec, bool) or ra is None or dec is None:
        raise InvalidQuery("ra and dec must be numbers in degrees")
    ra_arr, dec_arr = _positions(ra, dec)
    if ra_arr.shape != (1,):
        raise InvalidQuery("expected one position")
    return float(ra_arr[0]), float(dec_arr[0])


class CatsHTMService:
    """Cone searches and cross-matches against catsHTM catalogs.

    Coordinates are in degrees and radii and distances in arcsec, both in and out. A
    radius left as ``None`` takes the catalog's radius from the config.

    >>> service = CatsHTMService()  # wao-data, GLADEplus within 30 arcsec
    >>> host = service.nearest(261.2758, 28.8654)  # doctest: +SKIP
    >>> host.distance_arcsec, host.get("z_helio")  # doctest: +SKIP
    """

    def __init__(self, config: CatsHTMConfig | None = None) -> None:
        self.config = config if config is not None else CatsHTMConfig()

    @property
    def catalogs(self) -> tuple[str, ...]:
        """The configured catalogs, default first."""
        return tuple(self.config.catalogs)

    def cone_search(
        self,
        ra: float,
        dec: float,
        catalog: str | None = None,
        radius_arcsec: float | None = None,
    ) -> CatalogMatch:
        """Every source of ``catalog`` within the radius of one position, nearest first."""
        name = catalog or self.config.default_catalog
        return self.match_many([ra], [dec], name, radius_arcsec, nearest=False)[name][0]

    def nearest(
        self,
        ra: float,
        dec: float,
        catalog: str | None = None,
        radius_arcsec: float | None = None,
    ) -> CatalogSource | None:
        """The nearest source of ``catalog`` within the radius, or ``None``."""
        name = catalog or self.config.default_catalog
        return self.match_many([ra], [dec], name, radius_arcsec, nearest=True)[name][0].nearest

    def match_many(
        self,
        ra: Sequence[float] | npt.ArrayLike,
        dec: Sequence[float] | npt.ArrayLike,
        catalogs: str | Sequence[str] | None = None,
        radius_arcsec: RadiusArg = None,
        *,
        nearest: bool = True,
    ) -> dict[str, list[CatalogMatch]]:
        """Match many positions against one or more catalogs at once.

        Returns ``{catalog: [CatalogMatch, ...]}`` with one match per position, in input
        order. ``radius_arcsec`` is one number for all catalogs, a ``{catalog: radius}``
        mapping, or ``None`` for the configured radii. With ``nearest=True`` each match
        holds at most the nearest source.
        """
        ra_arr, dec_arr = _positions(ra, dec)
        names = self._catalog_names(catalogs)
        radii = {name: self._radius(name, radius_arcsec) for name in names}
        results: dict[str, list[CatalogMatch]] = {}
        for name in names:
            if len(ra_arr) == 0:
                results[name] = []
                continue
            with _lock, _translate_errors(name, self.config):
                _apply_locations(self.config)
                array = catsHTM.match_objects(
                    ra_arr,
                    dec_arr,
                    name,
                    radii[name],
                    coord_units="deg",
                    nearest=nearest,
                    verify_tls=self.config.verify_tls,
                )[name]
            results[name] = _to_matches(name, array, ra_arr, dec_arr, radii[name])
        return results

    def resolve(self, catalog: str | None, radius_arcsec: float | None) -> tuple[str, float]:
        """The validated catalog name and radius a query would use (defaults applied)."""
        name = validate_catalog_name(catalog or self.config.default_catalog)
        return name, self._radius(name, radius_arcsec)

    def _catalog_names(self, catalogs: str | Sequence[str] | None) -> list[str]:
        if catalogs is None:
            return [self.config.default_catalog]
        names = [catalogs] if isinstance(catalogs, str) else list(catalogs)
        if not names:
            raise InvalidQuery("no catalogs given")
        return list(dict.fromkeys(validate_catalog_name(name) for name in names))

    def _radius(self, catalog: str, radius_arcsec: RadiusArg) -> float:
        if radius_arcsec is None:
            radius = self.config.default_radius(catalog)
        elif isinstance(radius_arcsec, Mapping):
            radius = (
                radius_arcsec[catalog]
                if catalog in radius_arcsec
                else self.config.default_radius(catalog)
            )
        else:
            radius = radius_arcsec
        if isinstance(radius, bool) or not isinstance(radius, int | float):
            raise InvalidQuery(f"the radius for {catalog!r} must be a number of arcsec")
        radius = float(radius)
        if not math.isfinite(radius) or radius <= 0:
            raise InvalidQuery(f"the radius for {catalog!r} must be a positive number of arcsec")
        if radius > self.config.max_radius_arcsec:
            raise InvalidQuery(
                f"the radius for {catalog!r} ({radius:g} arcsec) exceeds the maximum of "
                f"{self.config.max_radius_arcsec:g} arcsec"
            )
        return radius


def _to_matches(
    catalog: str,
    array: np.ndarray,
    ra: npt.NDArray[np.float64],
    dec: npt.NDArray[np.float64],
    radius_arcsec: float,
) -> list[CatalogMatch]:
    """Turn one catalog's ``match_objects`` array into one :class:`CatalogMatch` per position.

    catsHTM stores RA and Dec, in radians, as a catalog's first two columns. They are
    converted to degrees here, the only place that sees radians.
    """
    all_fields = array.dtype.names or ()
    columns = [name for name in all_fields if name not in _FIXED_FIELDS]
    if len(columns) < 2:
        raise CatalogUnavailable(f"catalog {catalog!r} returned no RA/Dec columns")
    ra_field, dec_field = columns[0], columns[1]
    metadata = array.dtype.metadata or {}
    raw_units: Mapping[str, str] = metadata.get("units", {})
    units = {name: str(raw_units.get(name, "")).strip() for name in columns}
    units[ra_field] = units[dec_field] = "deg"
    frozen_units = MappingProxyType(units)

    sources: list[list[CatalogSource]] = [[] for _ in range(len(ra))]
    n_within = [0] * len(ra)
    for row in array:
        index = int(row["object"])
        values: dict[str, float | None] = {}
        for name in columns:
            value = float(row[name])
            if name in (ra_field, dec_field):
                value = math.degrees(value)
            values[name] = clean_value(value)
        sources[index].append(
            CatalogSource(
                catalog=catalog,
                ra=math.degrees(float(row[ra_field])),
                dec=math.degrees(float(row[dec_field])),
                distance_arcsec=float(row["dist"]),
                columns=MappingProxyType(values),
            )
        )
        n_within[index] = int(row["n_within"])

    return [
        CatalogMatch(
            catalog=catalog,
            ra=float(ra[i]),
            dec=float(dec[i]),
            radius_arcsec=radius_arcsec,
            sources=tuple(sources[i]),
            n_within=n_within[i],
            units=frozen_units,
        )
        for i in range(len(ra))
    ]
