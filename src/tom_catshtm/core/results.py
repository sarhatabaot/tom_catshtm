"""Result types of the catsHTM core: plain, immutable, in degrees and arcsec."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any


@dataclass(frozen=True)
class CatalogSource:
    """One catalog source near a queried position.

    ``ra`` and ``dec`` are in degrees and ``distance_arcsec`` in arcsec. ``columns`` holds
    every catalog column by name, with the RA/Dec columns converted to degrees and NaN
    (catsHTM's "no value") as ``None``.
    """

    catalog: str
    ra: float
    dec: float
    distance_arcsec: float
    columns: Mapping[str, float | None]

    def get(self, column: str, default: Any = None) -> Any:
        """A column's value, or ``default`` if the column is absent or has no value."""
        value = self.columns.get(column)
        return default if value is None else value

    def to_dict(self) -> dict[str, Any]:
        """A JSON-serializable representation."""
        return {
            "catalog": self.catalog,
            "ra": self.ra,
            "dec": self.dec,
            "distance_arcsec": self.distance_arcsec,
            "columns": dict(self.columns),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> CatalogSource:
        """Inverse of :meth:`to_dict`."""
        return cls(
            catalog=str(data["catalog"]),
            ra=float(data["ra"]),
            dec=float(data["dec"]),
            distance_arcsec=float(data["distance_arcsec"]),
            columns=MappingProxyType(dict(data["columns"])),
        )


@dataclass(frozen=True)
class CatalogMatch:
    """The result of searching one catalog around one position.

    ``sources`` are sorted by distance (nearest first). With a nearest-only query it holds
    at most one source, while ``n_within`` still counts every source within the radius.
    ``units`` maps column names to units as catsHTM reports them (RA/Dec as ``"deg"``).
    """

    catalog: str
    ra: float
    dec: float
    radius_arcsec: float
    sources: tuple[CatalogSource, ...] = ()
    n_within: int = 0
    units: Mapping[str, str] = field(default_factory=dict)

    @property
    def nearest(self) -> CatalogSource | None:
        """The nearest source, or ``None`` if nothing is within the radius."""
        return self.sources[0] if self.sources else None

    @property
    def column_names(self) -> tuple[str, ...]:
        """Column names in catalog order."""
        return tuple(self.units)

    def to_dict(self) -> dict[str, Any]:
        """A JSON-serializable representation."""
        return {
            "catalog": self.catalog,
            "ra": self.ra,
            "dec": self.dec,
            "radius_arcsec": self.radius_arcsec,
            "n_within": self.n_within,
            "units": dict(self.units),
            "sources": [source.to_dict() for source in self.sources],
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> CatalogMatch:
        """Inverse of :meth:`to_dict`, e.g. for results stored in a cache by a worker."""
        return cls(
            catalog=str(data["catalog"]),
            ra=float(data["ra"]),
            dec=float(data["dec"]),
            radius_arcsec=float(data["radius_arcsec"]),
            sources=tuple(CatalogSource.from_dict(s) for s in data["sources"]),
            n_within=int(data["n_within"]),
            units=MappingProxyType(dict(data["units"])),
        )


def clean_value(value: float) -> float | None:
    """A catalog value as a Python float, or ``None`` for NaN."""
    number = float(value)
    return None if math.isnan(number) else number
