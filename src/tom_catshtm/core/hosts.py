"""Host-galaxy association: the galaxy of a catalog (GLADEplus by default) nearest a position.

This replaces a host lookup that loads a galaxy catalog into memory (CAST's
``associate_galaxy``) with a catsHTM query that reads only the trixels around the position.

>>> from tom_catshtm.core import CatsHTMService, find_host
>>> host = find_host(CatsHTMService(), 197.448776, -23.383831)  # doctest: +SKIP
>>> host.name, host.distance_mpc, host.redshift  # doctest: +SKIP
('PGC 45657', 41.0, 0.00968)

A :class:`HostProfile` says which catalog columns hold the identifier, redshift and
luminosity distance. :data:`GLADEPLUS` describes GLADEplus as catsHTM-py names it.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

import numpy.typing as npt

from .config import validate_catalog_name
from .errors import ConfigurationError, InvalidQuery
from .names import source_name
from .results import CatalogMatch, CatalogSource
from .service import CatsHTMService

PROFILE_KEYS = frozenset(
    {
        "CATALOG",
        "RADIUS",
        "REQUIRE_DISTANCE",
        "ID_COLUMN",
        "ID_PREFIX",
        "REDSHIFT_COLUMN",
        "DISTANCE_COLUMN",
        "FLAG_COLUMN",
    }
)


@dataclass(frozen=True)
class HostProfile:
    """How to read host galaxies from a catalog.

    ``radius_arcsec`` is the default search radius. With ``require_distance`` the host is
    the nearest galaxy *that has a luminosity distance*; otherwise it is the nearest galaxy.
    A galaxy with an identifier is named ``"<id_prefix> <id>"``; one without is named from
    its position (``"GLADEplus J130947.71-232301.8"``).
    """

    catalog: str = "GLADEplus"
    radius_arcsec: float = 30.0
    require_distance: bool = False
    id_column: str | None = "pgc"
    id_prefix: str = "PGC"
    redshift_column: str | None = "z_helio"
    distance_column: str | None = "d_l"  # luminosity distance, Mpc
    flag_column: str | None = "dist_flag"

    def __post_init__(self) -> None:
        try:
            validate_catalog_name(self.catalog)
        except InvalidQuery as exc:
            raise ConfigurationError(f"host catalog: {exc}") from None
        radius = self.radius_arcsec
        if (
            isinstance(radius, bool)
            or not isinstance(radius, int | float)
            or not math.isfinite(radius)
            or radius <= 0
        ):
            raise ConfigurationError(f"host radius must be a positive number, not {radius!r}")
        if not isinstance(self.require_distance, bool):
            raise ConfigurationError("host REQUIRE_DISTANCE must be True or False")
        if self.require_distance and not self.distance_column:
            raise ConfigurationError("host REQUIRE_DISTANCE needs a DISTANCE_COLUMN")
        for what in ("id_column", "redshift_column", "distance_column", "flag_column"):
            value = getattr(self, what)
            if value is not None and (not isinstance(value, str) or not value):
                raise ConfigurationError(f"host {what.upper()} must be a column name or None")
        if not isinstance(self.id_prefix, str):
            raise ConfigurationError("host ID_PREFIX must be a string")

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, Any] | None) -> HostProfile:
        """Build a profile from upper-case keys (``settings.CATSHTM["HOST_GALAXY"]``).

        Missing keys keep the GLADEplus defaults; unknown keys are an error.
        """
        if mapping is None:
            return cls()
        if not isinstance(mapping, Mapping):
            raise ConfigurationError(f"HOST_GALAXY must be a dict, not {type(mapping).__name__}")
        unknown = sorted(set(mapping) - PROFILE_KEYS)
        if unknown:
            raise ConfigurationError(
                f"HOST_GALAXY has unknown keys {unknown}; expected some of {sorted(PROFILE_KEYS)}"
            )
        renamed = {"RADIUS": "radius_arcsec"}
        return cls(**{renamed.get(key, key.lower()): value for key, value in mapping.items()})

    def with_options(
        self, *, radius_arcsec: float | None = None, require_distance: bool | None = None
    ) -> HostProfile:
        """This profile with a different radius or distance requirement (``None`` keeps it)."""
        changes: dict[str, Any] = {}
        if radius_arcsec is not None:
            changes["radius_arcsec"] = radius_arcsec
        if require_distance is not None:
            changes["require_distance"] = require_distance
        return replace(self, **changes) if changes else self


GLADEPLUS = HostProfile()


@dataclass(frozen=True)
class HostGalaxy:
    """A host galaxy: identifier, position (deg), separation (arcsec), z and d_L (Mpc)."""

    catalog: str
    name: str
    identifier: int | None
    ra: float
    dec: float
    separation_arcsec: float
    redshift: float | None
    distance_mpc: float | None
    distance_flag: int | None

    def as_tuple(self) -> tuple[str, float | None, float | None]:
        """``(name, d_L in Mpc, redshift)``, the shape of CAST's ``associate_galaxy``."""
        return self.name, self.distance_mpc, self.redshift

    def to_dict(self) -> dict[str, Any]:
        """A JSON-serializable representation."""
        return {
            "catalog": self.catalog,
            "name": self.name,
            "identifier": self.identifier,
            "ra": self.ra,
            "dec": self.dec,
            "separation_arcsec": self.separation_arcsec,
            "redshift": self.redshift,
            "distance_mpc": self.distance_mpc,
            "distance_flag": self.distance_flag,
        }


def _number(source: CatalogSource, column: str | None) -> float | None:
    if column is None:
        return None
    value = source.get(column)
    return float(value) if isinstance(value, int | float) and math.isfinite(value) else None


def _whole(value: float | None) -> int | None:
    return int(value) if value is not None and float(value).is_integer() else None


def host_from_source(source: CatalogSource, profile: HostProfile = GLADEPLUS) -> HostGalaxy:
    """Read a catalog source as a :class:`HostGalaxy` according to ``profile``."""
    identifier = _whole(_number(source, profile.id_column))
    if identifier is not None:
        name = f"{profile.id_prefix} {identifier}".strip()
    else:
        name = source_name(source.catalog, source.ra, source.dec)
    return HostGalaxy(
        catalog=source.catalog,
        name=name,
        identifier=identifier,
        ra=source.ra,
        dec=source.dec,
        separation_arcsec=source.distance_arcsec,
        redshift=_number(source, profile.redshift_column),
        distance_mpc=_number(source, profile.distance_column),
        distance_flag=_whole(_number(source, profile.flag_column)),
    )


def pick_host(match: CatalogMatch, profile: HostProfile = GLADEPLUS) -> HostGalaxy | None:
    """The host among a match's sources (nearest first), or ``None``."""
    for source in match.sources:
        host = host_from_source(source, profile)
        if not profile.require_distance or host.distance_mpc is not None:
            return host
    return None


def find_host(
    service: CatsHTMService,
    ra: float,
    dec: float,
    profile: HostProfile = GLADEPLUS,
    radius_arcsec: float | None = None,
) -> HostGalaxy | None:
    """The host galaxy of one position (deg), within ``radius_arcsec`` or the profile's."""
    return find_hosts(service, [ra], [dec], profile, radius_arcsec)[0]


def find_hosts(
    service: CatsHTMService,
    ra: Sequence[float] | npt.ArrayLike,
    dec: Sequence[float] | npt.ArrayLike,
    profile: HostProfile = GLADEPLUS,
    radius_arcsec: float | None = None,
) -> list[HostGalaxy | None]:
    """Host galaxies of many positions in one catsHTM query, in input order."""
    radius = profile.radius_arcsec if radius_arcsec is None else radius_arcsec
    matches = service.match_many(
        ra, dec, profile.catalog, radius, nearest=not profile.require_distance
    )[profile.catalog]
    return [pick_host(match, profile) for match in matches]
