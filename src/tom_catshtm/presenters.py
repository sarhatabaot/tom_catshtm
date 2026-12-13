"""Turn query results into table-ready strings for templates."""

from __future__ import annotations

import re
from dataclasses import dataclass

import astropy.units as u
from astropy.coordinates import Angle

from .core import CatalogMatch, CatalogSource

# catsHTM names columns it has no name for col0, col1, ...; they are hidden by default.
_GENERIC = re.compile(r"^col\d+$")
_COORDINATES = ("ra", "dec")


@dataclass(frozen=True)
class ResultTable:
    headers: list[str]
    rows: list[list[str]]
    hidden_columns: int  # generic colN columns left out


def format_value(value: float | None) -> str:
    if value is None:
        return "—"
    if value.is_integer() and abs(value) < 1e15:
        return str(int(value))
    return f"{value:.6g}"


def _header(name: str, unit: str) -> str:
    return f"{name} ({unit})" if unit else name


def result_table(match: CatalogMatch) -> ResultTable:
    """Distance, RA, Dec, then the catalog's named columns (generic ``colN`` are hidden)."""
    names = match.column_names
    coordinate_columns = names[:2]  # catsHTM's first two columns are RA and Dec
    shown = [name for name in names if name not in coordinate_columns and not _GENERIC.match(name)]
    headers = ["Distance (″)", "RA (deg)", "Dec (deg)"] + [
        _header(name, match.units.get(name, "")) for name in shown
    ]
    rows = [
        [f"{source.distance_arcsec:.2f}", f"{source.ra:.6f}", f"{source.dec:+.6f}"]
        + [format_value(source.columns.get(name)) for name in shown]
        for source in match.sources
    ]
    hidden = sum(1 for name in names if _GENERIC.match(name))
    return ResultTable(headers=headers, rows=rows, hidden_columns=hidden)


def source_name(catalog: str, ra: float, dec: float) -> str:
    """An IAU-style name for a catalog source, e.g. ``GLADEplus J130947.71-232301.8``."""
    ra_text = Angle(ra, u.deg).to_string(unit=u.hour, sep="", precision=2, pad=True)
    dec_text = Angle(dec, u.deg).to_string(
        unit=u.deg, sep="", precision=1, alwayssign=True, pad=True
    )
    return f"{catalog} J{ra_text}{dec_text}"


def named_columns(source: CatalogSource) -> dict[str, float | None]:
    """The source's catalog columns, without RA/Dec and catsHTM's unnamed ``colN``."""
    names = list(source.columns)
    coordinates = set(names[:2])  # catsHTM's first two columns are RA and Dec
    return {
        name: value
        for name, value in source.columns.items()
        if name not in coordinates and not _GENERIC.match(name)
    }
