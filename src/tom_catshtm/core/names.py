"""IAU-style names for catalog sources, without astropy (the core needs only numpy)."""

from __future__ import annotations

import math

_RA_UNITS = 100  # hundredths of a second of time
_DEC_UNITS = 10  # tenths of an arcsecond


def jname(ra: float, dec: float) -> str:
    """``J`` + RA as ``hhmmss.ss`` + Dec as ``±ddmmss.s``, rounded, e.g. ``J130947.71-232301.8``.

    ``ra`` and ``dec`` are in degrees; RA wraps into [0, 360).
    """
    if not (math.isfinite(ra) and math.isfinite(dec)):
        raise ValueError(f"cannot name a source at RA {ra!r}, Dec {dec!r}")
    ra_units = round((ra % 360.0) / 15.0 * 3600.0 * _RA_UNITS) % (24 * 3600 * _RA_UNITS)
    hours, rest = divmod(ra_units, 3600 * _RA_UNITS)
    minutes, rest = divmod(rest, 60 * _RA_UNITS)
    seconds, fraction = divmod(rest, _RA_UNITS)

    dec_units = round(abs(dec) * 3600.0 * _DEC_UNITS)
    sign = "-" if dec < 0 and dec_units else "+"
    degrees, dec_rest = divmod(dec_units, 3600 * _DEC_UNITS)
    arcmin, dec_rest = divmod(dec_rest, 60 * _DEC_UNITS)
    arcsec, dec_fraction = divmod(dec_rest, _DEC_UNITS)
    return (
        f"J{hours:02d}{minutes:02d}{seconds:02d}.{fraction:02d}"
        f"{sign}{degrees:02d}{arcmin:02d}{arcsec:02d}.{dec_fraction:d}"
    )


def source_name(catalog: str, ra: float, dec: float) -> str:
    """A catalog source's name, e.g. ``GLADEplus J130947.71-232301.8``."""
    return f"{catalog} {jname(ra, dec)}"
