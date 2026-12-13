"""Write catsHTM results onto TOM targets as TargetExtras, and look up host galaxies.

- :func:`find_host` / :func:`associate_galaxy`: a target's host galaxy with the
  ``CATSHTM["HOST_GALAXY"]`` profile (GLADEplus by default). ``associate_galaxy`` keeps the
  ``(name, d_L, z)`` shape of CAST's ``candidates.gal_association.associate_galaxy``.
- :func:`write_host_extras`: the host as ``host_*`` extras.
- :func:`write_source_extras`: a catalog's nearest source as ``<catalog>.<column>`` extras,
  the keys the DataService uses.
- :func:`enrich_targets`: either of these for many targets, one catsHTM query per batch.
  The ``catshtm_hosts`` and ``catshtm_crossmatch`` management commands use it.
"""

from __future__ import annotations

import enum
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any

from django.db import transaction
from django.db.models import Q, QuerySet
from tom_targets.base_models import BaseTarget
from tom_targets.models import TargetExtra

from . import core
from .conf import get_service, get_settings
from .core import CatalogSource, HostGalaxy
from .presenters import named_columns

# HostGalaxy field → TargetExtra key. "host_galaxy" (the name) marks a target as done.
HOST_EXTRAS: Mapping[str, str] = {
    "name": "host_galaxy",
    "catalog": "host_catalog",
    "identifier": "host_id",
    "redshift": "host_redshift",
    "distance_mpc": "host_distance_mpc",
    "distance_flag": "host_distance_flag",
    "separation_arcsec": "host_separation_arcsec",
}
HOST_MARKER = HOST_EXTRAS["name"]


class Written(enum.StrEnum):
    """What a write did to one target."""

    WRITTEN = "written"
    KEPT = "kept"  # it already had values, and overwrite was off
    CLEARED = "cleared"  # overwrite found nothing, so old values were removed
    NOT_FOUND = "not found"
    WOULD_WRITE = "would write"  # dry run
    SKIPPED = "skipped (no RA/Dec)"


# --- host galaxies -------------------------------------------------------------------


def find_host(
    ra: float,
    dec: float,
    radius_arcsec: float | None = None,
    *,
    require_distance: bool | None = None,
) -> HostGalaxy | None:
    """The host galaxy nearest ``ra``/``dec`` (deg) with the configured profile.

    ``radius_arcsec`` and ``require_distance`` override the profile's. Raises
    :class:`~tom_catshtm.core.CatsHTMPluginError` if the catalog can't be queried.
    """
    profile = get_settings().host.with_options(
        radius_arcsec=radius_arcsec, require_distance=require_distance
    )
    return core.find_host(get_service(), ra, dec, profile)


def associate_galaxy(
    ra: float, dec: float, radius: float | None = None
) -> tuple[str | None, float | None, float | None]:
    """``(name, d_L in Mpc, redshift)`` of the host galaxy, or ``(None, None, None)``.

    A drop-in for CAST's ``associate_galaxy(ra, dec, radius=30.0)``; the radius defaults to
    the profile's (30 arcsec for GLADEplus). Names are ``"PGC <number>"`` where the catalog
    has one, else a position-based name. Catalog errors raise
    :class:`~tom_catshtm.core.CatsHTMPluginError`, as a missing CSV did before.
    """
    host = find_host(ra, dec, radius)
    return host.as_tuple() if host is not None else (None, None, None)


def host_extras(host: HostGalaxy) -> dict[str, Any]:
    """The extras :func:`write_host_extras` writes for ``host`` (values that exist)."""
    values = host.to_dict()
    return {key: values[field] for field, key in HOST_EXTRAS.items() if values[field] is not None}


def write_host_extras(
    target: BaseTarget, host: HostGalaxy | None, *, overwrite: bool = False
) -> Written:
    """Store ``host`` as ``host_*`` extras of ``target``.

    A target that already has a ``host_galaxy`` extra is left alone unless ``overwrite``;
    with ``overwrite``, old ``host_*`` extras are replaced, or removed if ``host`` is None.
    """
    values = host_extras(host) if host is not None else None
    return _replace_extras(
        target, Q(key__in=list(HOST_EXTRAS.values())), Q(key=HOST_MARKER), values, overwrite
    )


# --- any catalog ---------------------------------------------------------------------


def source_extras(source: CatalogSource) -> dict[str, Any]:
    """``{"<catalog>.<column>": value}`` for the named columns, plus the separation."""
    extras = {
        f"{source.catalog}.{name}": value
        for name, value in named_columns(source).items()
        if value is not None
    }
    extras[f"{source.catalog}.separation_arcsec"] = source.distance_arcsec
    return extras


def write_source_extras(
    target: BaseTarget, catalog: str, source: CatalogSource | None, *, overwrite: bool = False
) -> Written:
    """Store ``source`` as ``<catalog>.<column>`` extras of ``target``.

    A target with any ``<catalog>.`` extra is left alone unless ``overwrite``.
    """
    prefix = Q(key__startswith=f"{catalog}.")
    values = source_extras(source) if source is not None else None
    return _replace_extras(target, prefix, prefix, values, overwrite)


def _extra_value(value: Any) -> str:
    if isinstance(value, float) and value.is_integer() and abs(value) < 1e15:
        return str(int(value))
    return str(value)


def _replace_extras(
    target: BaseTarget,
    owned: Q,
    marker: Q,
    values: Mapping[str, Any] | None,
    overwrite: bool,
) -> Written:
    with transaction.atomic():
        existing = TargetExtra.objects.select_for_update().filter(owned, target=target)
        if not overwrite and existing.filter(marker).exists():
            return Written.KEPT
        deleted, _ = existing.delete()
        if values is None:
            return Written.CLEARED if deleted else Written.NOT_FOUND
        for key, value in values.items():
            # one save() each, so TOM fills in the typed value fields
            TargetExtra.objects.create(target=target, key=key, value=_extra_value(value))
    return Written.WRITTEN


# --- many targets --------------------------------------------------------------------


def has_host(overwrite: bool) -> Q | None:
    """Targets :func:`enrich_targets` should leave alone for host extras."""
    return None if overwrite else Q(targetextra__key=HOST_MARKER)


def has_source(catalog: str, overwrite: bool) -> Q | None:
    """Targets :func:`enrich_targets` should leave alone for ``catalog`` extras."""
    return None if overwrite else Q(targetextra__key__startswith=f"{catalog}.")


def enrich_targets[T](
    targets: QuerySet[Any],
    *,
    lookup: Callable[[Sequence[float], Sequence[float]], Sequence[T | None]],
    write: Callable[[BaseTarget, T | None], Written],
    done: Q | None = None,
    batch_size: int = 500,
    dry_run: bool = False,
    report: Callable[[BaseTarget, T | None, Written], None] | None = None,
) -> Counter[Written]:
    """Look up and write results for ``targets``, ``batch_size`` positions per query.

    ``lookup(ras, decs)`` returns one result (or ``None``) per position; ``write(target,
    result)`` stores it. Targets matching ``done`` count as kept without a query, and
    targets without RA/Dec as skipped. Returns how many targets ended each way.
    """
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1")
    counts: Counter[Written] = Counter()
    if done is not None:
        kept = targets.filter(done).values("pk")
        counts[Written.KEPT] = targets.filter(pk__in=kept).count()
        targets = targets.exclude(pk__in=kept)
    no_position = Q(ra__isnull=True) | Q(dec__isnull=True)
    counts[Written.SKIPPED] = targets.filter(no_position).count()
    targets = targets.exclude(no_position).order_by("pk")

    for batch in _batches(targets.iterator(chunk_size=batch_size), batch_size):
        results = lookup([float(t.ra) for t in batch], [float(t.dec) for t in batch])
        for target, result in zip(batch, results, strict=True):
            if dry_run:
                outcome = Written.WOULD_WRITE if result is not None else Written.NOT_FOUND
            else:
                outcome = write(target, result)
            counts[outcome] += 1
            if report is not None:
                report(target, result, outcome)
    return +counts  # drop zero counts


def _batches[T](items: Iterable[T], size: int) -> Iterable[list[T]]:
    batch: list[T] = []
    for item in items:
        batch.append(item)
        if len(batch) == size:
            yield batch
            batch = []
    if batch:
        yield batch
