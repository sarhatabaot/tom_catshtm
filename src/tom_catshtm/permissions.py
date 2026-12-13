"""Target visibility, matching TOM's own target detail page on 2.x and 3.x."""

from __future__ import annotations

from typing import Any

from django.core.exceptions import PermissionDenied
from django.http import Http404
from tom_targets.base_models import BaseTarget
from tom_targets.models import Target


def get_visible_target(user: Any, pk: int) -> BaseTarget:
    """The target ``pk`` if ``user`` may view it; 404 if it doesn't exist, 403 otherwise.

    TOM 3.x has ``tom_targets.permissions.targets_for_user`` (public targets plus guardian
    permissions). TOM 2.x checks guardian's object permission ``view_target``.
    """
    try:
        target = Target.objects.get(pk=pk)
    except Target.DoesNotExist:
        raise Http404("No such target") from None
    try:
        from tom_targets.permissions import (  # pyright: ignore[reportMissingImports]
            targets_for_user,
        )
    except ImportError:  # TOM 2.x
        permission = f"{Target._meta.app_label}.view_target"
        allowed = user.has_perm(permission, target)
    else:
        allowed = targets_for_user(user, Target.objects.filter(pk=pk), "view_target").exists()
    if not allowed:
        raise PermissionDenied("You do not have permission to view this target")
    return target
