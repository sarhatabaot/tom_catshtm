"""TOM integration points: URLs, navbar, target tab, REST API (TOM 2.22 and 3.x)."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from django.apps import apps
from django.contrib.auth.models import User
from django.http import HttpResponse
from django.test import Client
from django.urls import reverse
from tom_targets.base_models import BaseTarget

from tom_catshtm import apps as apps_module
from tom_catshtm.apps import TABS_AND_NAV_DICTS_SINCE, tom_major_version, tom_version

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("catshtm_settings")]

TOM3 = tom_major_version() >= 3
HAS_APP_TABS = tom_version() >= TABS_AND_NAV_DICTS_SINCE


@pytest.fixture
def client_in(client: Client, user: User) -> Client:
    client.force_login(user)
    return client


def test_urls_are_mounted_by_include_url_paths() -> None:
    # tests/urls.py only includes tom_common.urls, as a real TOM does.
    assert reverse("tom_catshtm:cone-search") == "/catshtm/"
    assert reverse("tom_catshtm:target-crossmatch", kwargs={"pk": 3}) == "/catshtm/target/3/"


def test_api_routes_are_on_toms_router() -> None:
    assert reverse("api:catshtm-cone-list") == "/api/catshtm/cone/"
    assert reverse("api:catshtm-targets-detail", kwargs={"pk": 3}) == "/api/catshtm/targets/3/"


@pytest.mark.parametrize(
    ("tom", "expected_type"),
    [((2, 22), str), ((2, 26), str), ((2, 27), dict), ((2, 31), dict), ((3, 0), dict)],
)
def test_nav_items_format_follows_tom_version(
    monkeypatch: pytest.MonkeyPatch, tom: tuple[int, int], expected_type: type
) -> None:
    monkeypatch.setattr(apps_module, "tom_version", lambda: tom)
    config = apps.get_app_config("tom_catshtm")
    assert isinstance(config, apps_module.TomCatshtmConfig)
    items = config.nav_items()
    assert len(items) == 1 and isinstance(items[0], expected_type)


@pytest.mark.parametrize(
    ("installed", "expected"), [("2.31.2", (2, 31)), ("3.2.1", (3, 2)), ("not.a.version", (3, 0))]
)
def test_tom_version_reads_major_and_minor(
    monkeypatch: pytest.MonkeyPatch, installed: str, expected: tuple[int, int]
) -> None:
    monkeypatch.setattr(apps_module, "version", lambda _name: installed)
    assert tom_version() == expected


def test_navbar_shows_link(client_in: Client) -> None:
    html = client_in.get("/").content.decode()
    assert 'href="/catshtm/"' in html
    assert ">catsHTM</a>" in html


@pytest.mark.skipif(not HAS_APP_TABS, reason="target_detail_tabs arrived in TOM 2.27")
def test_target_page_has_lazy_catshtm_tab(client_in: Client, target: BaseTarget) -> None:
    response = client_in.get(reverse("targets:detail", kwargs={"pk": target.pk}))
    assert response.status_code == 200
    html = response.content.decode()
    assert 'href="#catshtm"' in html  # the tab
    assert f'hx-get="/catshtm/target/{target.pk}/?catalog=SYNTH"' in html
    assert 'hx-trigger="intersect once"' in html  # queried only when the tab is shown


def test_target_tab_context_reads_object() -> None:
    from tom_catshtm.templatetags.catshtm_tags import target_tab_context

    class FakeTarget:
        pk, ra, dec = 7, 1.0, 2.0

    context = target_tab_context({"object": FakeTarget()})
    assert context["trigger"] == "intersect once"
    assert context["catalogs"][0]["url"] == "/catshtm/target/7/?catalog=SYNTH"


# --- REST API -------------------------------------------------------------------------


def test_api_cone(client_in: Client) -> None:
    response = client_in.get("/api/catshtm/cone/", {"ra": 10.5, "dec": 0, "catalog": "SYNTH"})
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "done"
    assert data["result"]["n_within"] == 2


def assert_refused(response: HttpResponse) -> None:
    """A refusal under ``/api/``: TOM 3.x leaves it a 401/403; TOM 2.22's
    Raise403Middleware turns every 403, ``/api/`` included, into a login redirect."""
    if TOM3:
        assert response.status_code in (401, 403)
    else:
        assert response.status_code == 302
        assert response["Location"].startswith(reverse("login"))


def test_api_requires_authentication(client: Client) -> None:
    assert_refused(client.get("/api/catshtm/cone/", {"ra": 10.5, "dec": 0}))


def test_api_invalid(client_in: Client) -> None:
    response = client_in.get("/api/catshtm/cone/", {"ra": 500, "dec": 0})
    assert response.status_code == 400
    assert response.json()["error"]["kind"] == "invalid"


def test_api_pending(client_in: Client, set_catshtm: Callable[..., None]) -> None:
    set_catshtm(TASK_BACKEND="tests.web.test_jobs.fake_enqueue")
    response = client_in.get("/api/catshtm/cone/", {"ra": 10.5, "dec": 0})
    assert response.status_code == 202, response.json()


def test_api_target(client_in: Client, target: BaseTarget) -> None:
    response = client_in.get(f"/api/catshtm/targets/{target.pk}/", {"catalog": "SYNTH"})
    assert response.status_code == 200
    assert response.json()["result"]["ra"] == pytest.approx(target.ra)


def test_api_target_forbidden(client: Client, other_user: User, target: BaseTarget) -> None:
    client.force_login(other_user)
    response = client.get(f"/api/catshtm/targets/{target.pk}/")
    assert_refused(response)
    if TOM3:
        assert response.status_code == 403
        assert response.json()["error"]["kind"] == "forbidden"


def test_api_target_missing(client_in: Client) -> None:
    assert client_in.get("/api/catshtm/targets/999999/").status_code == 404


def test_api_target_bad_pk(client_in: Client) -> None:
    assert client_in.get("/api/catshtm/targets/abc/").status_code == 404


def test_api_response_matches_format_json(client_in: Client, target: BaseTarget) -> None:
    api = client_in.get(f"/api/catshtm/targets/{target.pk}/").json()
    html_json = client_in.get(f"/catshtm/target/{target.pk}/?format=json").json()
    assert api == html_json
