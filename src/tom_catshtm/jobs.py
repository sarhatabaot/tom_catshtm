"""Run catsHTM queries without blocking web requests: results go through the Django cache.

The flow is the same for every ``TASK_BACKEND``:

1. A view builds a :class:`Query` and calls :func:`request_query`.
2. A finished result (or a recent error) in the results cache is returned at once.
3. Otherwise, with the ``sync`` backend the query runs now. With a queue, a *pending*
   marker is added with ``cache.add`` (so each query is queued once, however many
   requests ask) and a job is enqueued. The view renders a "pending" partial that polls.
4. The worker runs :func:`run_query_job`, which stores the outcome under the same key.
   The next poll finds it.

The cache must be shared by web and worker processes (file, database, Redis or
Memcached; not ``LocMemCache``). TOM's default file-based cache is shared on one host.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from dataclasses import dataclass
from typing import Any, Literal, cast

from django.core.cache import caches

from . import backends
from .conf import PluginSettings, get_service, get_settings
from .core import (
    CatalogMatch,
    CatalogNotFound,
    CatalogUnavailable,
    CatsHTMPluginError,
    CatsHTMService,
    ConfigurationError,
    InvalidQuery,
    check_position,
)

logger = logging.getLogger(__name__)

JOB_VERSION = 1
_KEY_PREFIX = "tom_catshtm:v1:"
# Positions and radii are rounded so that equivalent queries share a cache entry.
_POSITION_DECIMALS = 7  # 1e-7 deg ~ 0.4 mas
_RADIUS_DECIMALS = 3

Status = Literal["pending", "done", "error"]
ErrorKind = Literal["invalid", "forbidden", "not_found", "unavailable", "configuration", "internal"]

_ERROR_KINDS: tuple[tuple[type[CatsHTMPluginError], ErrorKind], ...] = (
    (InvalidQuery, "invalid"),
    (CatalogNotFound, "not_found"),
    (CatalogUnavailable, "unavailable"),
    (ConfigurationError, "configuration"),
)


@dataclass(frozen=True)
class Query:
    """One cone search: catalog, position (deg) and radius (arcsec), validated and rounded."""

    catalog: str
    ra: float
    dec: float
    radius_arcsec: float

    @classmethod
    def build(
        cls,
        ra: object,
        dec: object,
        catalog: str | None = None,
        radius_arcsec: float | None = None,
        *,
        service: CatsHTMService | None = None,
    ) -> Query:
        """Validate and normalize; raises :class:`InvalidQuery`. Defaults come from settings."""
        service = service if service is not None else get_service()
        ra_f, dec_f = check_position(ra, dec)
        name, radius = service.resolve(catalog, radius_arcsec)
        return cls(
            catalog=name,
            ra=round(ra_f, _POSITION_DECIMALS),
            dec=round(dec_f, _POSITION_DECIMALS),
            radius_arcsec=round(radius, _RADIUS_DECIMALS),
        )

    def to_job(self) -> dict[str, Any]:
        """The JSON-serializable payload a worker receives."""
        return {
            "v": JOB_VERSION,
            "catalog": self.catalog,
            "ra": self.ra,
            "dec": self.dec,
            "radius_arcsec": self.radius_arcsec,
        }

    @classmethod
    def from_job(cls, job: dict[str, Any]) -> Query:
        if job.get("v") != JOB_VERSION:
            raise InvalidQuery(f"unsupported job version {job.get('v')!r}")
        return cls(
            catalog=str(job["catalog"]),
            ra=float(job["ra"]),
            dec=float(job["dec"]),
            radius_arcsec=float(job["radius_arcsec"]),
        )

    def cache_key(self, plugin_settings: PluginSettings) -> str:
        """Depends on the query and on where catalogs come from (different copies may differ)."""
        payload = json.dumps(
            [
                self.catalog,
                self.ra,
                self.dec,
                self.radius_arcsec,
                list(plugin_settings.core.locations),
                plugin_settings.core.cache_dir,
            ]
        )
        return _KEY_PREFIX + hashlib.sha256(payload.encode()).hexdigest()


@dataclass(frozen=True)
class Outcome:
    """What a view shows for a query: pending, a result, or an error message."""

    status: Status
    match: CatalogMatch | None = None
    error_kind: ErrorKind | None = None
    message: str | None = None
    queued_at: float | None = None  # epoch seconds, for pending outcomes

    @property
    def is_final(self) -> bool:
        return self.status != "pending"

    def waited_seconds(self, now: float | None = None) -> float:
        if self.queued_at is None:
            return 0.0
        return max(0.0, (time.time() if now is None else now) - self.queued_at)

    def to_stored(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "match": None if self.match is None else self.match.to_dict(),
            "error_kind": self.error_kind,
            "message": self.message,
            "queued_at": self.queued_at,
        }

    @classmethod
    def from_stored(cls, data: dict[str, Any]) -> Outcome:
        match = data.get("match")
        return cls(
            status=cast(Status, data["status"]),
            match=None if match is None else CatalogMatch.from_dict(match),
            error_kind=cast("ErrorKind | None", data.get("error_kind")),
            message=data.get("message"),
            queued_at=data.get("queued_at"),
        )

    def to_json(self) -> dict[str, Any]:
        """The public JSON shape of the results endpoints."""
        data: dict[str, Any] = {"status": self.status}
        if self.match is not None:
            data["result"] = self.match.to_dict()
        if self.status == "error":
            data["error"] = {"kind": self.error_kind, "message": self.message}
        if self.status == "pending":
            data["waited_seconds"] = round(self.waited_seconds(), 1)
        return data


def error_outcome(exc: CatsHTMPluginError) -> Outcome:
    kind: ErrorKind = "internal"
    for error_type, error_kind in _ERROR_KINDS:
        if isinstance(exc, error_type):
            kind = error_kind
            break
    return Outcome(status="error", error_kind=kind, message=str(exc))


def _store(plugin_settings: PluginSettings, query: Query, outcome: Outcome) -> None:
    ttl = plugin_settings.result_ttl if outcome.status == "done" else plugin_settings.error_ttl
    caches[plugin_settings.results_cache].set(
        query.cache_key(plugin_settings), outcome.to_stored(), ttl
    )


def execute(query: Query, plugin_settings: PluginSettings | None = None) -> Outcome:
    """Run ``query`` now and store its outcome. Plugin errors become error outcomes."""
    plugin_settings = plugin_settings or get_settings()
    service = CatsHTMService(plugin_settings.core)
    try:
        match = service.cone_search(query.ra, query.dec, query.catalog, query.radius_arcsec)
    except CatsHTMPluginError as exc:
        outcome = error_outcome(exc)
    else:
        outcome = Outcome(status="done", match=match)
    _store(plugin_settings, query, outcome)
    return outcome


def cached_outcome(query: Query, plugin_settings: PluginSettings | None = None) -> Outcome | None:
    """The stored outcome for ``query`` (pending, done or error), if any."""
    plugin_settings = plugin_settings or get_settings()
    stored = caches[plugin_settings.results_cache].get(query.cache_key(plugin_settings))
    return None if stored is None else Outcome.from_stored(stored)


def request_query(query: Query, plugin_settings: PluginSettings | None = None) -> Outcome:
    """The outcome to show for ``query`` now; runs or queues it if needed (see module doc)."""
    plugin_settings = plugin_settings or get_settings()
    existing = cached_outcome(query, plugin_settings)
    if existing is not None and existing.is_final:
        return existing

    _, enqueue = backends.resolve(plugin_settings.task_backend)
    if enqueue is None:
        return execute(query, plugin_settings)
    if existing is not None:  # already queued
        return existing

    cache = caches[plugin_settings.results_cache]
    key = query.cache_key(plugin_settings)
    pending = Outcome(status="pending", queued_at=time.time())
    if not cache.add(key, pending.to_stored(), plugin_settings.pending_ttl):
        # Another request queued it (or finished it) in the meantime.
        return cached_outcome(query, plugin_settings) or pending
    try:
        enqueue(query.to_job())
    except Exception as exc:
        cache.delete(key)
        logger.exception("tom_catshtm: could not queue %s", query)
        return Outcome(
            status="error",
            error_kind="unavailable",
            message=f"could not queue the catsHTM query: {exc}",
        )
    # Immediate backends (e.g. django-tasks' default) have already run the job.
    return cached_outcome(query, plugin_settings) or pending


def run_query_job(job: dict[str, Any]) -> None:
    """Worker entry point for every task backend: run the job and store its outcome."""
    plugin_settings = get_settings()
    try:
        query = Query.from_job(job)
    except (InvalidQuery, KeyError, TypeError, ValueError):
        logger.exception("tom_catshtm: dropping malformed job %r", job)
        return
    try:
        execute(query, plugin_settings)
    except Exception:
        # A bug, not a catalog problem: record it so pollers stop waiting, then re-raise
        # so the worker logs and reports the failure.
        _store(
            plugin_settings,
            query,
            Outcome(status="error", error_kind="internal", message="unexpected error; see logs"),
        )
        raise
