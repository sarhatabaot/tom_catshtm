from __future__ import annotations

from types import MappingProxyType
from typing import Any

import pytest
from django.template import Context, Template
from tom_targets.base_models import BaseTarget

from tests.web.conftest import make_target
from tom_catshtm.checks import check_catshtm_settings
from tom_catshtm.core import CatalogMatch, CatalogSource
from tom_catshtm.presenters import format_value, result_table

# --- template tag ---------------------------------------------------------------------


def render_panel(target: BaseTarget, *args: str) -> str:
    extra = " ".join(f'"{a}"' for a in args)
    template = Template("{% load catshtm_tags %}{% catshtm_crossmatch target " + extra + " %}")
    return template.render(Context({"target": target}))


@pytest.mark.django_db
def test_panel_has_one_htmx_slot_per_catalog(settings: Any) -> None:
    settings.CATSHTM = {"CATALOGS": {"GLADEplus": 30, "WISE": 3}}
    target = make_target("t", 10.0, 1.0)
    html = render_panel(target)
    base = f"/catshtm/target/{target.pk}/"
    assert f'hx-get="{base}?catalog=GLADEplus"' in html
    assert f'hx-get="{base}?catalog=WISE"' in html
    assert html.count('hx-trigger="load"') == 2
    assert "within 3″" in html


@pytest.mark.django_db
def test_panel_catalog_subset(settings: Any) -> None:
    settings.CATSHTM = {"CATALOGS": {"GLADEplus": 30, "WISE": 3}}
    html = render_panel(make_target("t", 10.0, 1.0), "WISE, NOTCONFIGURED")
    assert "catalog=WISE" in html
    assert "catalog=GLADEplus" not in html
    assert "NOTCONFIGURED" not in html


@pytest.mark.django_db
def test_panel_without_position() -> None:
    html = render_panel(make_target("comet", None, None))
    assert "no RA/Dec" in html
    assert "hx-get" not in html


# --- system checks --------------------------------------------------------------------


def ids(settings: Any, **catshtm: Any) -> list[str]:
    settings.CATSHTM = catshtm
    return [message.id or "" for message in check_catshtm_settings()]


def test_check_ok(settings: Any) -> None:
    assert ids(settings, TASK_BACKEND="sync") == []


def test_check_invalid_settings(settings: Any) -> None:
    assert ids(settings, CATALOGS={"GLADEplus": -1}) == ["tom_catshtm.E001"]


def test_check_bad_backend(settings: Any) -> None:
    assert ids(settings, TASK_BACKEND="no.such.enqueue") == ["tom_catshtm.E002"]


def test_check_missing_cache(settings: Any) -> None:
    assert ids(settings, TASK_BACKEND="sync", RESULTS_CACHE="nope") == ["tom_catshtm.E003"]


def test_check_unshared_cache_with_queue(settings: Any) -> None:
    settings.CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
    assert ids(settings, TASK_BACKEND="tests.web.test_jobs.fake_enqueue") == ["tom_catshtm.W001"]
    assert ids(settings, TASK_BACKEND="sync") == []  # fine when nothing runs elsewhere


# --- presenters -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "text"),
    [(None, "—"), (45657.0, "45657"), (0.00968, "0.00968"), (41.00982, "41.0098"), (-3.0, "-3")],
)
def test_format_value(value: float | None, text: str) -> None:
    assert format_value(value) == text


def test_result_table_hides_generic_columns() -> None:
    columns = {"ra": 10.0, "dec": 1.0, "col2": 7.0, "pgc": 45657.0, "d_l": None}
    source = CatalogSource("GLADEplus", 10.0, 1.0, 1.234, MappingProxyType(columns))
    match = CatalogMatch(
        "GLADEplus",
        10.0,
        1.0,
        30.0,
        (source,),
        1,
        MappingProxyType({"ra": "deg", "dec": "deg", "col2": "", "pgc": "", "d_l": "Mpc"}),
    )
    table = result_table(match)
    assert table.headers == ["Distance (″)", "RA (deg)", "Dec (deg)", "pgc", "d_l (Mpc)"]
    assert table.rows == [["1.23", "10.000000", "+1.000000", "45657", "—"]]
    assert table.hidden_columns == 1
