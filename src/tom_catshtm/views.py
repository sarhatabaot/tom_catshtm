"""Cone-search page and results endpoints (HTML partials for HTMX, or JSON).

The same results are available from TOM's REST API (see :mod:`tom_catshtm.api`).

Results endpoints always answer quickly: a finished result, an error message, or a
*pending* partial that re-requests itself every ``POLL_INTERVAL`` seconds (HTMX
``hx-trigger="load delay:..."``) until a worker has stored the result. See
:mod:`tom_catshtm.jobs`.

HTML partials are returned with status 200 even for errors, because HTMX does not swap
4xx/5xx responses by default. JSON responses use real status codes.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.views import View

from .conf import get_settings
from .core import InvalidQuery
from .forms import ConeSearchForm, TargetCrossmatchForm
from .jobs import Outcome, Query, request_query
from .permissions import get_visible_target
from .presenters import result_table

RESULTS_TEMPLATE = "tom_catshtm/partials/results.html"
# After this long pending, the partial suggests checking that a worker is running.
SLOW_PENDING_SECONDS = 30

_JSON_STATUS = {
    "done": 200,
    "pending": 202,
    "invalid": 400,
    "not_found": 404,
    "unavailable": 503,
    "forbidden": 403,
    "configuration": 500,
    "internal": 500,
}


def is_htmx(request: HttpRequest) -> bool:
    return request.headers.get("HX-Request") == "true"


def wants_json(request: HttpRequest) -> bool:
    """``?format=json``, or an ``Accept: application/json`` request that isn't from HTMX."""
    if request.GET.get("format") == "json":
        return True
    return not is_htmx(request) and "application/json" in request.headers.get("Accept", "")


def results_context(outcome: Outcome, query: Query | None, poll_url: str) -> dict[str, Any]:
    """Context for ``results.html``; also usable by your own templates."""
    waited = outcome.waited_seconds()
    return {
        "outcome": outcome,
        "query": query,
        "poll_url": poll_url,
        "poll_interval": get_settings().poll_interval,
        "waited_seconds": int(waited),
        "slow": waited >= SLOW_PENDING_SECONDS,
        "table": None if outcome.match is None else result_table(outcome.match),
    }


def json_status(outcome: Outcome) -> int:
    """The HTTP status for ``outcome`` in JSON responses."""
    key = outcome.status if outcome.status != "error" else (outcome.error_kind or "internal")
    return _JSON_STATUS.get(key, 500)


def invalid_outcome(message: str) -> Outcome:
    return Outcome(status="error", error_kind="invalid", message=message)


def cone_outcome(params: Any) -> tuple[Outcome, Query | None]:
    """Run or look up the cone search described by ``params`` (a QueryDict or dict)."""
    form = ConeSearchForm(params)
    if not form.is_valid():
        return invalid_outcome(_form_errors(form)), None
    data = form.cleaned_data
    try:
        query = Query.build(data["ra"], data["dec"], data["catalog"], data["radius"])
    except InvalidQuery as exc:
        return invalid_outcome(str(exc)), None
    return request_query(query), query


def target_outcome(user: Any, pk: int, params: Any) -> tuple[Outcome, Query | None]:
    """Run or look up the search around target ``pk``.

    Raises ``Http404`` or ``PermissionDenied`` like TOM's target page.
    """
    target = get_visible_target(user, pk)
    form = TargetCrossmatchForm(params)
    if not form.is_valid():
        return invalid_outcome(_form_errors(form)), None
    if target.ra is None or target.dec is None:
        return invalid_outcome("This target has no RA/Dec to search around."), None
    try:
        query = Query.build(
            target.ra, target.dec, form.cleaned_data["catalog"], form.cleaned_data["radius"]
        )
    except InvalidQuery as exc:
        return invalid_outcome(str(exc)), None
    return request_query(query), query


def respond(
    request: HttpRequest, outcome: Outcome, query: Query | None, poll_url: str
) -> HttpResponse:
    if wants_json(request):
        return JsonResponse(outcome.to_json(), status=json_status(outcome))
    return render(request, RESULTS_TEMPLATE, results_context(outcome, query, poll_url))


def forbidden(request: HttpRequest, message: str) -> HttpResponse:
    """403, answered here rather than by TOM's Raise403Middleware, which redirects to the
    login page: an HTMX slot gets an error partial instead of a whole login page."""
    outcome = Outcome(status="error", error_kind="forbidden", message=message)
    if is_htmx(request):
        return respond(request, outcome, None, "")
    if wants_json(request):
        return JsonResponse(outcome.to_json(), status=403)
    response = render(request, RESULTS_TEMPLATE, results_context(outcome, None, ""))
    response.status_code = 403
    return response


def _form_errors(form: Any) -> str:
    return "; ".join(f"{field}: {' '.join(errors)}" for field, errors in form.errors.items())


def results_url(query: Query) -> str:
    params = {
        "ra": repr(query.ra),
        "dec": repr(query.dec),
        "catalog": query.catalog,
        "radius": repr(query.radius_arcsec),
    }
    return f"{reverse('tom_catshtm:cone-results')}?{urlencode(params)}"


class ConeSearchView(LoginRequiredMixin, View):
    """A page with a cone-search form. With HTMX the form loads results in place; without
    JavaScript, submitting reloads the page with the results (or a pending notice)."""

    template_name = "tom_catshtm/cone_search.html"

    def get(self, request: HttpRequest) -> HttpResponse:
        bound = any(key in request.GET for key in ("ra", "dec"))
        form = ConeSearchForm(request.GET if bound else None)
        context: dict[str, Any] = {"form": form, "results": None}
        if bound and form.is_valid():
            data = form.cleaned_data
            try:
                query = Query.build(data["ra"], data["dec"], data["catalog"], data["radius"])
            except InvalidQuery as exc:
                form.add_error(None, str(exc))
            else:
                context["results"] = results_context(
                    request_query(query), query, results_url(query)
                )
        return render(request, self.template_name, context)


class ConeResultsView(LoginRequiredMixin, View):
    """Results of a cone search: ``?ra=&dec=&catalog=&radius=`` (partial or JSON)."""

    def get(self, request: HttpRequest) -> HttpResponse:
        outcome, query = cone_outcome(request.GET)
        return respond(request, outcome, query, "" if query is None else results_url(query))


class TargetCrossmatchView(LoginRequiredMixin, View):
    """Sources around a target: ``target/<pk>/?catalog=&radius=`` (partial or JSON).

    Requires permission to view the target, as TOM's target page does.
    """

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        try:
            outcome, query = target_outcome(request.user, pk, request.GET)
        except PermissionDenied as exc:
            return forbidden(request, str(exc))
        return respond(request, outcome, query, request.get_full_path())
