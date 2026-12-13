from __future__ import annotations

from typing import Any

import pytest

from tom_catshtm.conf import PluginSettings, get_service, get_settings
from tom_catshtm.core import WAO_DATA_URL, ConfigurationError


def test_defaults() -> None:
    plugin = PluginSettings.from_mapping(None)
    assert plugin.core.locations == (WAO_DATA_URL,)
    assert plugin.task_backend == "auto"
    assert plugin.results_cache == "default"
    assert (plugin.result_ttl, plugin.error_ttl, plugin.pending_ttl) == (86400, 60, 900)
    assert plugin.poll_interval == 2.0


def test_core_and_web_keys_are_split() -> None:
    plugin = PluginSettings.from_mapping(
        {"LOCATIONS": ["/data"], "CATALOGS": {"GLADEplus": 10}, "TASK_BACKEND": "dramatiq"}
    )
    assert plugin.core.locations == ("/data",)
    assert dict(plugin.core.catalogs) == {"GLADEplus": 10.0}
    assert plugin.task_backend == "dramatiq"


@pytest.mark.parametrize(
    ("mapping", "message"),
    [
        ({"TASKS_BACKEND": "sync"}, "unknown keys"),
        ({"TASK_BACKEND": "celery"}, "not one of"),
        ({"TASK_BACKEND": ""}, "TASK_BACKEND"),
        ({"RESULTS_CACHE": ""}, "RESULTS_CACHE"),
        ({"RESULT_TTL": 0}, "RESULT_TTL"),
        ({"ERROR_TTL": 1.5}, "ERROR_TTL"),
        ({"PENDING_TTL": True}, "PENDING_TTL"),
        ({"POLL_INTERVAL": 0.1}, "POLL_INTERVAL"),
        ({"CATALOGS": {"GLADEplus": -1}}, "positive"),
    ],
)
def test_invalid(mapping: dict[str, Any], message: str) -> None:
    with pytest.raises(ConfigurationError, match=message):
        PluginSettings.from_mapping(mapping)


def test_dotted_backend_is_accepted() -> None:
    plugin = PluginSettings.from_mapping({"TASK_BACKEND": "myproj.tasks.enqueue_catshtm"})
    assert plugin.task_backend == "myproj.tasks.enqueue_catshtm"


def test_get_settings_follows_django_settings(settings: Any) -> None:
    settings.CATSHTM = {"CATALOGS": {"WISE": 3}}
    assert get_settings().core.default_catalog == "WISE"
    settings.CATSHTM = {"CATALOGS": {"GAIADR3": 2}}  # setting_changed clears the cache
    assert get_settings().core.default_catalog == "GAIADR3"
    assert get_service().catalogs == ("GAIADR3",)
