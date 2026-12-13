from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any
from urllib.parse import urlencode

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.urls import reverse
from tom_targets.base_models import BaseTarget
from tom_targets.models import Target

from tests.web.conftest import make_target

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("catshtm_settings")]

HTMX = {"HX-Request": "true"}


@pytest.fixture
def client_in(client: Client, user: User) -> Client:
    client.force_login(user)
    return client


def results_url(**params: Any) -> str:
    return f"{reverse('tom_catshtm:cone-results')}?{urlencode(params)}"


def target_url(target: BaseTarget, **params: Any) -> str:
    url = reverse("tom_catshtm:target-crossmatch", kwargs={"pk": target.pk})
    return f"{url}?{urlencode(params)}" if params else url


@pytest.mark.parametrize(
    "url",
    [
        lambda: reverse("tom_catshtm:cone-search"),
        lambda: results_url(ra=10.5, dec=0, catalog="SYNTH"),
        lambda: reverse("tom_catshtm:target-crossmatch", kwargs={"pk": 1}),
    ],
)
def test_login_required(client: Client, url: Callable[[], str]) -> None:
    response = client.get(url())
    assert response.status_code == 302
    assert "login" in response["Location"]


def test_results_partial(client_in: Client) -> None:
    response = client_in.get(results_url(ra=10.5, dec=0, catalog="SYNTH"), headers=HTMX)
    assert response.status_code == 200
    html = response.content.decode()
    assert "catshtm-done" in html
    assert "2 sources in SYNTH" in html
    assert "<td>0.00</td>" in html and "<td>10.00</td>" in html
    assert "z_helio" in html


def test_results_json(client_in: Client) -> None:
    response = client_in.get(results_url(ra=10.5, dec=0, catalog="SYNTH", format="json"))
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "done"
    assert [s["columns"]["pgc"] for s in data["result"]["sources"]] == [1.0, 2.0]


def test_accept_json_without_htmx(client_in: Client) -> None:
    response = client_in.get(
        results_url(ra=10.5, dec=0, catalog="SYNTH"), headers={"Accept": "application/json"}
    )
    assert response["Content-Type"] == "application/json"


def test_invalid_form_partial_is_200_for_htmx(client_in: Client) -> None:
    response = client_in.get(results_url(ra=500, dec=0, catalog="SYNTH"), headers=HTMX)
    assert response.status_code == 200  # HTMX swaps only 2xx by default
    assert "catshtm-error" in response.content.decode()


def test_invalid_form_json_is_400(client_in: Client) -> None:
    response = client_in.get(results_url(ra=10, dec=0, catalog="NOPE", format="json"))
    assert response.status_code == 400
    assert response.json()["error"]["kind"] == "invalid"


def test_radius_above_maximum(client_in: Client) -> None:
    response = client_in.get(
        results_url(ra=10, dec=0, catalog="SYNTH", radius=99999, format="json")
    )
    assert response.status_code == 400


def test_catalog_unavailable_json_is_503(
    client_in: Client, set_catshtm: Callable[..., None], tmp_path: Any
) -> None:
    set_catshtm(LOCATIONS=[str(tmp_path / "not-mounted")])
    response = client_in.get(results_url(ra=10.5, dec=0, catalog="SYNTH", format="json"))
    assert response.status_code == 503
    assert response.json()["error"]["kind"] == "unavailable"


def test_pending_partial_polls_itself(client_in: Client, set_catshtm: Callable[..., None]) -> None:
    set_catshtm(TASK_BACKEND="tests.web.test_jobs.fake_enqueue", POLL_INTERVAL=3)
    url = results_url(ra=10.5, dec=0, catalog="SYNTH")
    response = client_in.get(url, headers=HTMX)
    html = response.content.decode()
    assert "catshtm-pending" in html
    assert 'hx-trigger="load delay:3.0s"' in html
    assert 'hx-swap="outerHTML"' in html
    assert "hx-get=" in html and "/catshtm/results/?" in html


def test_pending_json_is_202(client_in: Client, set_catshtm: Callable[..., None]) -> None:
    set_catshtm(TASK_BACKEND="tests.web.test_jobs.fake_enqueue")
    response = client_in.get(results_url(ra=10.5, dec=0, catalog="SYNTH", format="json"))
    assert response.status_code == 202
    assert response.json()["status"] == "pending"


def test_target_results(client_in: Client, target: BaseTarget) -> None:
    response = client_in.get(target_url(target, catalog="SYNTH", format="json"))
    assert response.status_code == 200
    data = response.json()
    assert data["result"]["ra"] == pytest.approx(target.ra)
    assert data["result"]["n_within"] == 2


def test_target_partial_polls_its_own_url(
    client_in: Client, target: BaseTarget, set_catshtm: Callable[..., None]
) -> None:
    set_catshtm(TASK_BACKEND="tests.web.test_jobs.fake_enqueue")
    url = target_url(target, catalog="SYNTH")
    html = client_in.get(url, headers=HTMX).content.decode()
    assert f'hx-get="{url}"' in html


def test_target_default_catalog(client_in: Client, target: BaseTarget) -> None:
    response = client_in.get(target_url(target, format="json"))
    assert response.json()["result"]["catalog"] == "SYNTH"


def test_target_forbidden_view_answers_403(other_user: User, target: BaseTarget) -> None:
    from django.test import RequestFactory

    from tom_catshtm.views import TargetCrossmatchView

    view = TargetCrossmatchView.as_view()
    for params in ({"catalog": "SYNTH"}, {"catalog": "SYNTH", "format": "json"}):
        request = RequestFactory().get(target_url(target, **params))
        request.user = other_user
        response = view(request, pk=target.pk)
        assert response.status_code == 403
    assert json.loads(response.content)["error"]["kind"] == "forbidden"


def test_target_forbidden_in_a_tom_redirects_like_tom_pages(
    client: Client, other_user: User, target: BaseTarget
) -> None:
    # TOM's Raise403Middleware turns 403s outside /api/ into a redirect with a message.
    client.force_login(other_user)
    assert client.get(target_url(target, catalog="SYNTH")).status_code == 302


def test_target_forbidden_htmx_gets_error_partial(
    client: Client, other_user: User, target: BaseTarget
) -> None:
    client.force_login(other_user)
    response = client.get(target_url(target, catalog="SYNTH"), headers=HTMX)
    assert response.status_code == 200
    html = response.content.decode()
    assert "catshtm-error" in html and "permission" in html


def test_target_missing(client_in: Client) -> None:
    response = client_in.get(reverse("tom_catshtm:target-crossmatch", kwargs={"pk": 999999}))
    assert response.status_code == 404


def test_target_without_position(client_in: Client, user: User) -> None:
    from guardian.shortcuts import assign_perm

    target = make_target("comet", None, None)
    assign_perm(f"{Target._meta.app_label}.view_target", user, target)
    response = client_in.get(target_url(target, format="json"))
    assert response.status_code == 400
    assert "no RA/Dec" in response.json()["error"]["message"]


def test_target_unconfigured_catalog_is_rejected(client_in: Client, target: BaseTarget) -> None:
    response = client_in.get(target_url(target, catalog="GAIADR3", format="json"))
    assert response.status_code == 400


def test_cone_search_page_renders_form(client_in: Client) -> None:
    response = client_in.get(reverse("tom_catshtm:cone-search"))
    assert response.status_code == 200
    html = response.content.decode()
    assert 'hx-get="/catshtm/results/"' in html
    assert 'hx-target="#catshtm-results"' in html
    assert "catshtm-done" not in html


def test_cone_search_page_without_javascript_shows_results(client_in: Client) -> None:
    params = urlencode({"ra": 10.5, "dec": 0, "catalog": "SYNTH"})
    url = f"{reverse('tom_catshtm:cone-search')}?{params}"
    html = client_in.get(url).content.decode()
    assert "catshtm-done" in html
    assert "2 sources in SYNTH" in html


def test_cone_search_page_shows_form_errors(client_in: Client) -> None:
    url = f"{reverse('tom_catshtm:cone-search')}?{urlencode({'ra': 500, 'dec': 0})}"
    html = client_in.get(url).content.decode()
    assert "text-danger" in html
    assert "catshtm-done" not in html
