"""Read ``settings.CATSHTM`` into the core config plus the plugin's web/task settings.

One dict configures everything::

    CATSHTM = {
        # core (see tom_catshtm.core.CatsHTMConfig)
        "LOCATIONS": ["https://wao-data.org/catsHTM"],
        "CACHE_DIR": "~/.cache/catsHTM",
        "CATALOGS": {"GLADEplus": 30},
        "VERIFY_TLS": True,
        "MAX_RADIUS_ARCSEC": 3600,
        # web / background work
        "TASK_BACKEND": "auto",        # auto | sync | django_tasks | dramatiq | "dotted.path"
        "RESULTS_CACHE": "default",    # Django cache alias shared by web and worker processes
        "RESULT_TTL": 86400,           # seconds a finished result is kept
        "ERROR_TTL": 60,               # seconds an error is kept before the query is retried
        "PENDING_TTL": 900,            # seconds before a queued job is assumed lost and re-queued
        "POLL_INTERVAL": 2,            # seconds between HTMX polls while a job is pending
        # host galaxies (see tom_catshtm.core.HostProfile); GLADEplus by default
        "HOST_GALAXY": {"CATALOG": "GLADEplus", "RADIUS": 30, "REQUIRE_DISTANCE": False},
    }
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from django.conf import settings
from django.core.signals import setting_changed
from django.dispatch import receiver

from .core import CatsHTMConfig, CatsHTMService, ConfigurationError, HostProfile
from .core.config import CONFIG_KEYS as CORE_KEYS

SETTING_NAME = "CATSHTM"

BUILTIN_BACKENDS = ("auto", "sync", "django_tasks", "dramatiq")

_WEB_DEFAULTS: dict[str, Any] = {
    "TASK_BACKEND": "auto",
    "RESULTS_CACHE": "default",
    "RESULT_TTL": 86400,
    "ERROR_TTL": 60,
    "PENDING_TTL": 900,
    "POLL_INTERVAL": 2,
}


@dataclass(frozen=True)
class PluginSettings:
    """Everything ``settings.CATSHTM`` configures."""

    core: CatsHTMConfig
    task_backend: str
    results_cache: str
    result_ttl: int
    error_ttl: int
    pending_ttl: int
    poll_interval: float
    host: HostProfile

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, Any] | None) -> PluginSettings:
        mapping = {} if mapping is None else mapping
        if not isinstance(mapping, Mapping):
            raise ConfigurationError(f"CATSHTM must be a dict, not {type(mapping).__name__}")
        known = CORE_KEYS | set(_WEB_DEFAULTS) | {"HOST_GALAXY"}
        unknown = sorted(set(mapping) - known)
        if unknown:
            raise ConfigurationError(
                f"CATSHTM has unknown keys {unknown}; expected some of {sorted(known)}"
            )
        core = CatsHTMConfig.from_mapping({k: v for k, v in mapping.items() if k in CORE_KEYS})
        web = {**_WEB_DEFAULTS, **{k: v for k, v in mapping.items() if k in _WEB_DEFAULTS}}

        backend = web["TASK_BACKEND"]
        if not isinstance(backend, str) or not backend:
            raise ConfigurationError("TASK_BACKEND must be a backend name or a dotted path")
        if backend not in BUILTIN_BACKENDS and "." not in backend:
            raise ConfigurationError(
                f"TASK_BACKEND {backend!r} is not one of {list(BUILTIN_BACKENDS)} "
                "nor a dotted path to an enqueue function"
            )
        if not isinstance(web["RESULTS_CACHE"], str) or not web["RESULTS_CACHE"]:
            raise ConfigurationError("RESULTS_CACHE must be a cache alias")
        for key in ("RESULT_TTL", "ERROR_TTL", "PENDING_TTL"):
            value = web[key]
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ConfigurationError(f"{key} must be a positive whole number of seconds")
        poll = web["POLL_INTERVAL"]
        if isinstance(poll, bool) or not isinstance(poll, int | float) or not 0.2 <= poll <= 60:
            raise ConfigurationError("POLL_INTERVAL must be between 0.2 and 60 seconds")

        return cls(
            core=core,
            task_backend=backend,
            results_cache=web["RESULTS_CACHE"],
            result_ttl=web["RESULT_TTL"],
            error_ttl=web["ERROR_TTL"],
            pending_ttl=web["PENDING_TTL"],
            poll_interval=float(poll),
            host=HostProfile.from_mapping(mapping.get("HOST_GALAXY")),
        )


@lru_cache(maxsize=1)
def get_settings() -> PluginSettings:
    """The plugin settings for this process, read once from ``settings.CATSHTM``."""
    return PluginSettings.from_mapping(getattr(settings, SETTING_NAME, None))


def get_service() -> CatsHTMService:
    """A query service using the configured locations and catalogs."""
    return CatsHTMService(get_settings().core)


@receiver(setting_changed)
def _reset_on_setting_change(*, setting: str, **kwargs: Any) -> None:
    if setting in (SETTING_NAME, "CACHES", "INSTALLED_APPS"):
        get_settings.cache_clear()
        from . import backends

        backends.resolve.cache_clear()
