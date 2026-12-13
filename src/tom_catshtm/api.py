"""REST API on TOM's shared router (``/api/``), registered from ``tom_catshtm/urls.py``.

- ``GET /api/catshtm/cone/?ra=&dec=&catalog=&radius=``
- ``GET /api/catshtm/targets/<pk>/?catalog=&radius=``

Responses are the same JSON as the HTML endpoints' ``?format=json`` (status 200 done,
202 pending, 400 invalid, 404 not found, 503 unavailable). Unlike those endpoints, these
paths are under ``/api/``, so TOM's ``Raise403Middleware`` leaves refusals as real 403s,
and TOM's API authentication (tokens, sessions) applies.
"""

from __future__ import annotations

from typing import Any

from django.core.exceptions import PermissionDenied
from rest_framework import permissions, viewsets
from rest_framework.request import Request
from rest_framework.response import Response

from .jobs import Outcome
from .views import cone_outcome, json_status, target_outcome


class ConeSearchViewSet(viewsets.ViewSet):
    """Sources of a configured catalog within a radius of a position."""

    permission_classes = (permissions.IsAuthenticated,)

    def list(self, request: Request) -> Response:
        outcome, _ = cone_outcome(request.query_params)
        return Response(outcome.to_json(), status=json_status(outcome))


class TargetCrossmatchViewSet(viewsets.ViewSet):
    """Sources of a configured catalog around a target you may view."""

    permission_classes = (permissions.IsAuthenticated,)
    lookup_value_regex = r"[0-9]+"

    def retrieve(self, request: Request, pk: Any = None) -> Response:
        try:
            outcome, _ = target_outcome(request.user, int(pk), request.query_params)
        except PermissionDenied as exc:  # an unknown target stays DRF's plain 404
            outcome = Outcome(status="error", error_kind="forbidden", message=str(exc))
        return Response(outcome.to_json(), status=json_status(outcome))
