"""Configuration of the catsHTM core.

The Django layer builds a :class:`CatsHTMConfig` from ``settings.CATSHTM`` with
:meth:`CatsHTMConfig.from_mapping`. Plain scripts can construct one directly.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any

from .errors import ConfigurationError, InvalidQuery

WAO_DATA_URL = "https://wao-data.org/catsHTM"
DEFAULT_LOCATIONS: tuple[str, ...] = (WAO_DATA_URL,)
DEFAULT_CACHE_DIR = "~/.cache/catsHTM"
DEFAULT_CATALOGS: Mapping[str, float] = MappingProxyType({"GLADEplus": 30.0})
DEFAULT_MAX_RADIUS_ARCSEC = 3600.0

# Catalog names become directory names and URL paths inside catsHTM: allow only the
# characters real catalog names use, so a name can never escape a location.
_CATALOG_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_+\-]{0,63}$")

CONFIG_KEYS = frozenset({"LOCATIONS", "CACHE_DIR", "CATALOGS", "VERIFY_TLS", "MAX_RADIUS_ARCSEC"})


def validate_catalog_name(name: object) -> str:
    """Return ``name`` if it is a safe catalog name, else raise :class:`InvalidQuery`."""
    if not isinstance(name, str) or not _CATALOG_NAME.fullmatch(name):
        raise InvalidQuery(f"{name!r} is not a valid catalog name")
    return name


def _positive_finite(value: object, what: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ConfigurationError(f"{what} must be a number, not {value!r}")
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise ConfigurationError(f"{what} must be a positive number, not {value!r}")
    return number


@dataclass(frozen=True)
class CatsHTMConfig:
    """Where catalogs come from, and which catalogs to offer.

    ``locations`` lists folders and ``http(s)://`` servers in order of preference; each
    catalog is read whole from the first one that has it. The default is the wao-data
    server, with downloaded files cached in ``cache_dir``. ``catalogs`` maps each catalog
    to offer to its default search radius in arcsec; the first one is the default catalog.
    """

    locations: tuple[str, ...] = DEFAULT_LOCATIONS
    cache_dir: str = DEFAULT_CACHE_DIR
    catalogs: Mapping[str, float] = field(default_factory=lambda: dict(DEFAULT_CATALOGS))
    verify_tls: bool = True
    max_radius_arcsec: float = DEFAULT_MAX_RADIUS_ARCSEC

    def __post_init__(self) -> None:
        if isinstance(self.locations, str) or not self.locations:
            raise ConfigurationError("LOCATIONS must be a non-empty list of folders or URLs")
        for location in self.locations:
            if not isinstance(location, str) or not location.strip():
                raise ConfigurationError(f"LOCATIONS has an invalid entry: {location!r}")
        if not isinstance(self.cache_dir, str) or not self.cache_dir.strip():
            raise ConfigurationError(f"CACHE_DIR must be a path, not {self.cache_dir!r}")
        if not isinstance(self.catalogs, Mapping) or not self.catalogs:
            raise ConfigurationError("CATALOGS must map at least one catalog name to a radius")
        catalogs: dict[str, float] = {}
        for name, radius in self.catalogs.items():
            try:
                validate_catalog_name(name)
            except InvalidQuery as exc:
                raise ConfigurationError(f"CATALOGS: {exc}") from None
            catalogs[name] = _positive_finite(radius, f"CATALOGS[{name!r}]")
        if not isinstance(self.verify_tls, bool):
            raise ConfigurationError(f"VERIFY_TLS must be True or False, not {self.verify_tls!r}")
        max_radius = _positive_finite(self.max_radius_arcsec, "MAX_RADIUS_ARCSEC")
        for name, radius in catalogs.items():
            if radius > max_radius:
                raise ConfigurationError(
                    f"CATALOGS[{name!r}] = {radius} arcsec exceeds MAX_RADIUS_ARCSEC = {max_radius}"
                )
        # Normalize: immutable, plain floats, tuple of str.
        object.__setattr__(self, "locations", tuple(self.locations))
        object.__setattr__(self, "catalogs", MappingProxyType(catalogs))
        object.__setattr__(self, "max_radius_arcsec", max_radius)

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, Any] | None) -> CatsHTMConfig:
        """Build a config from a settings-style mapping (``settings.CATSHTM``).

        Keys are upper case: ``LOCATIONS``, ``CACHE_DIR``, ``CATALOGS``, ``VERIFY_TLS``,
        ``MAX_RADIUS_ARCSEC``. Missing keys take the defaults; unknown keys are an error,
        so typos don't silently fall back to defaults.
        """
        if mapping is None:
            return cls()
        if not isinstance(mapping, Mapping):
            raise ConfigurationError(f"CATSHTM must be a dict, not {type(mapping).__name__}")
        unknown = sorted(set(mapping) - CONFIG_KEYS)
        if unknown:
            raise ConfigurationError(
                f"CATSHTM has unknown keys {unknown}; expected some of {sorted(CONFIG_KEYS)}"
            )
        kwargs: dict[str, Any] = {}
        if "LOCATIONS" in mapping:
            locations = mapping["LOCATIONS"]
            if isinstance(locations, str):
                raise ConfigurationError("LOCATIONS must be a list, e.g. ['/data/catsHTM']")
            kwargs["locations"] = tuple(str(loc) for loc in locations)
        if "CACHE_DIR" in mapping:
            kwargs["cache_dir"] = str(mapping["CACHE_DIR"])
        if "CATALOGS" in mapping:
            kwargs["catalogs"] = mapping["CATALOGS"]
        if "VERIFY_TLS" in mapping:
            kwargs["verify_tls"] = mapping["VERIFY_TLS"]
        if "MAX_RADIUS_ARCSEC" in mapping:
            kwargs["max_radius_arcsec"] = mapping["MAX_RADIUS_ARCSEC"]
        return cls(**kwargs)

    @property
    def default_catalog(self) -> str:
        """The first configured catalog."""
        return next(iter(self.catalogs))

    def default_radius(self, catalog: str) -> float:
        """The configured radius for ``catalog`` in arcsec; raises if it isn't configured."""
        try:
            return self.catalogs[catalog]
        except KeyError:
            raise InvalidQuery(
                f"no default radius for catalog {catalog!r}; pass radius_arcsec or add it to "
                "CATSHTM['CATALOGS']"
            ) from None

    def locations_key(self) -> tuple[tuple[str, ...], str]:
        """What catsHTM's process-wide location state depends on."""
        return self.locations, self.cache_dir
