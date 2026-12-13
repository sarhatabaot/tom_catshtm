"""catsHTM as a ``tom_catalogs`` harvester: the nearest catalog source becomes a new target.

Registered by ``TomCatshtmConfig.harvester_classes`` (used when ``TOM_HARVESTER_CLASSES`` /
``INCLUDE_HARVESTER_CLASSES`` are not set) or listed in those settings as
``"tom_catshtm.harvester.CatsHTMHarvester"``. Search terms:

- ``197.448776 -23.383831``: RA Dec in degrees, default catalog and radius
- ``13:09:47.7 -23:23:01.8 30``: sexagesimal RA (hours) and Dec, radius 30 arcsec
- ``GLADEplus: 197.448776, -23.383831, 10``: a configured catalog by name
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

import astropy.units as u
import numpy as np
from astropy.coordinates import Angle, Latitude, Longitude
from tom_catalogs.harvester import AbstractHarvester
from tom_targets.base_models import BaseTarget

from .conf import get_settings
from .core import CatalogSource, CatsHTMPluginError, CatsHTMService, InvalidQuery
from .presenters import source_name

logger = logging.getLogger(__name__)

_CATALOG_PREFIX = re.compile(r"^\s*([A-Za-z][A-Za-z0-9_+\-]*)\s*:\s+(.*)$")


@dataclass(frozen=True)
class SearchTerm:
    catalog: str | None
    ra: float
    dec: float
    radius_arcsec: float | None


def _degrees(angle: Angle) -> float:
    # astropy's annotations give .degree a union that float() does not accept
    return float(np.asarray(angle.degree))


def parse_term(term: str) -> SearchTerm:
    """Parse ``[CATALOG:] RA Dec [radius]``; raises :class:`InvalidQuery`."""
    catalog = None
    prefix = _CATALOG_PREFIX.match(term)
    if prefix:
        catalog, term = prefix.group(1), prefix.group(2)
    parts = term.replace(",", " ").split()
    if len(parts) not in (2, 3):
        raise InvalidQuery("expected 'RA Dec' or 'RA Dec radius', optionally after 'CATALOG: '")
    ra_text, dec_text = parts[0], parts[1]
    try:
        if ":" in ra_text or any(c in ra_text.lower() for c in "hms"):
            ra = _degrees(Longitude(ra_text, unit=u.hourangle))
            dec = _degrees(Latitude(dec_text, unit=u.deg))  # rejects |dec| > 90
        else:
            ra, dec = float(ra_text), float(dec_text)
        radius = float(parts[2]) if len(parts) == 3 else None
    except (ValueError, u.UnitsError) as exc:
        raise InvalidQuery(f"could not read the position {term!r}: {exc}") from None
    return SearchTerm(catalog, ra, dec, radius)


class CatsHTMHarvester(AbstractHarvester):
    """The nearest source in a catsHTM catalog to a position."""

    name = "catsHTM"
    help_text = "RA Dec [radius″], degrees or hh:mm:ss dd:mm:ss; optional 'CATALOG: ' prefix"

    def query(self, term: str) -> None:
        """Find the nearest source; on any problem, leave ``catalog_data`` empty.

        ``tom_catalogs`` then reports "Object not found". The reason is logged and kept in
        ``self.error``.
        """
        self.catalog_data = {}
        self.error: str | None = None
        configured = get_settings().core.catalogs
        try:
            search = parse_term(term)
            if search.catalog is not None and search.catalog not in configured:
                raise InvalidQuery(f"catalog {search.catalog!r} is not in CATSHTM['CATALOGS']")
            source = CatsHTMService(get_settings().core).nearest(
                search.ra, search.dec, search.catalog, search.radius_arcsec
            )
        except CatsHTMPluginError as exc:
            self.error = str(exc)
            logger.info("catsHTM harvester: %s (term %r)", exc, term)
            return
        if source is not None:
            self.catalog_data = {"source": source}

    def to_target(self) -> BaseTarget:
        target = super().to_target()  # raises MissingDataException when nothing was found
        source: CatalogSource = self.catalog_data["source"]
        target.type = "SIDEREAL"
        target.name = source_name(source.catalog, source.ra, source.dec)
        target.ra = source.ra
        target.dec = source.dec
        return target
