"""Django system checks: report a bad ``CATSHTM`` setup at startup, not on first query."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.checks import CheckMessage, Error, Warning, register

from . import backends
from .conf import SETTING_NAME, PluginSettings
from .core import ConfigurationError

_NOT_SHARED = (
    "django.core.cache.backends.locmem.LocMemCache",
    "django.core.cache.backends.dummy.DummyCache",
)


@register()
def check_catshtm_settings(app_configs: Any = None, **kwargs: Any) -> list[CheckMessage]:
    try:
        plugin_settings = PluginSettings.from_mapping(getattr(settings, SETTING_NAME, None))
    except ConfigurationError as exc:
        return [Error(f"{SETTING_NAME}: {exc}", id="tom_catshtm.E001")]

    messages: list[CheckMessage] = []
    try:
        backend, enqueue = backends.resolve(plugin_settings.task_backend)
    except ConfigurationError as exc:
        return [Error(f"{SETTING_NAME}: {exc}", id="tom_catshtm.E002")]

    caches_setting = getattr(settings, "CACHES", {})
    alias = plugin_settings.results_cache
    if alias not in caches_setting:
        messages.append(
            Error(
                f"{SETTING_NAME}['RESULTS_CACHE'] is {alias!r}, which is not in CACHES",
                id="tom_catshtm.E003",
            )
        )
    elif enqueue is not None and caches_setting[alias].get("BACKEND") in _NOT_SHARED:
        messages.append(
            Warning(
                f"catsHTM queries run in a {backend!r} worker, but the results cache {alias!r} "
                f"({caches_setting[alias]['BACKEND']}) is not shared between processes, so "
                "results will not reach the web server.",
                hint="Use a file, database, Redis or Memcached cache, or TASK_BACKEND 'sync'.",
                id="tom_catshtm.W001",
            )
        )
    return messages
