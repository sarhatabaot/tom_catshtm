"""``{% load catshtm_tags %}{% catshtm_crossmatch target %}`` puts the catsHTM panel on a page.

Works on TOM 2.x and 3.x. The panel loads its results with HTMX, which TOM's base
template includes, so the page itself never waits for a catalog.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

from django import template
from django.urls import reverse

from ..conf import get_settings

register = template.Library()


def crossmatch_panel_context(
    target: Any, catalogs: str | None = None, trigger: str = "load"
) -> dict[str, Any]:
    """Context for ``tom_catshtm/partials/crossmatch_panel.html``.

    ``catalogs`` optionally limits the panel to some configured catalogs, comma-separated.
    ``trigger`` is the HTMX trigger that loads each catalog: ``"load"`` (default), or e.g.
    ``"intersect once"`` to wait until the panel is visible.
    """
    configured = get_settings().core.catalogs
    names = list(configured)
    if catalogs:
        wanted = [name.strip() for name in catalogs.split(",") if name.strip()]
        names = [name for name in wanted if name in configured]
    base = reverse("tom_catshtm:target-crossmatch", kwargs={"pk": target.pk})
    return {
        "target": target,
        "trigger": trigger,
        "has_position": target.ra is not None and target.dec is not None,
        "catalogs": [
            {
                "name": name,
                "radius": configured[name],
                "url": f"{base}?{urlencode({'catalog': name})}",
            }
            for name in names
        ],
    }


@register.inclusion_tag("tom_catshtm/partials/crossmatch_panel.html")
def catshtm_crossmatch(target: Any, catalogs: str | None = None) -> dict[str, Any]:
    """The catsHTM panel for ``target``: ``{% catshtm_crossmatch target %}`` or
    ``{% catshtm_crossmatch target "GLADEplus" %}``."""
    return crossmatch_panel_context(target, catalogs)


def target_tab_context(context: Any) -> dict[str, Any]:
    """Context for the TOM 3.x "catsHTM" target tab (``TomCatshtmConfig.target_detail_tabs``).

    TOM passes the target page's template context. Catalogs load only once the tab is
    shown (``intersect once``), so opening a target page doesn't query them.
    """
    target = context.get("target") or context.get("object")
    return crossmatch_panel_context(target, trigger="intersect once")
