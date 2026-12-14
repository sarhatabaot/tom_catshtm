from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version
from typing import Any

from django.apps import AppConfig
from django.urls import include, path

# TOM 2.27 replaced template-path nav_items with dicts and added target_detail_tabs.
TABS_AND_NAV_DICTS_SINCE = (2, 27)


def tom_version() -> tuple[int, int]:
    """The installed tomtoolkit's (major, minor) version ((3, 0) if it can't be told)."""
    try:
        major, minor = version("tomtoolkit").split(".")[:2]
        return int(major), int(minor)
    except (PackageNotFoundError, ValueError):
        return 3, 0


def tom_major_version() -> int:
    """The installed tomtoolkit's major version (3 if it can't be told)."""
    return tom_version()[0]


class TomCatshtmConfig(AppConfig):
    """Django app for the catsHTM TOM plugin, with its TOM Toolkit integration points.

    | Integration point     | TOM 2.22 to 2.26 | TOM 2.27+, 3.x |
    |-----------------------|------------------|-----------------|
    | include_url_paths     | yes           | yes               |
    | nav_items             | yes (list of templates) | yes (list of dicts) |
    | harvester_classes     | yes           | if ``tom_catalogs`` is installed |
    | target_detail_tabs    | no: use ``{% catshtm_crossmatch object %}`` | yes |
    | data_services         | no            | 3.x, or 2.x with ``tom_dataservices`` installed |

    The REST API registers itself on TOM's shared router from ``urls.py``.
    """

    name = "tom_catshtm"
    verbose_name = "catsHTM catalogs"
    url_prefix = "catshtm/"

    def ready(self) -> None:
        from . import checks  # noqa: F401  (registers the system checks)

    def include_url_paths(self) -> list[Any]:
        """Mount the plugin's pages at ``/catshtm/`` (namespace ``tom_catshtm``)."""
        return [path(self.url_prefix, include(f"{self.name}.urls"))]

    def nav_items(self) -> list[Any]:
        """A "catsHTM" navbar link to the cone-search page."""
        partial = f"{self.name}/partials/navbar_link.html"
        if tom_version() < TABS_AND_NAV_DICTS_SINCE:
            return [partial]
        return [{"partial": partial}]

    def target_detail_tabs(self) -> list[dict[str, str]]:
        """A "catsHTM" tab on the target page (TOM 2.27+); catalogs load when it is opened."""
        return [
            {
                "partial": f"{self.name}/partials/target_tab.html",
                "context": f"{self.name}.templatetags.catshtm_tags.target_tab_context",
                "label": "catsHTM",
            }
        ]

    def data_services(self) -> list[dict[str, str]]:
        """The catsHTM cone search as a TOM 3.x DataService (creates targets from sources)."""
        return [{"class": f"{self.name}.dataservice.CatsHTMDataService"}]

    def harvester_classes(self) -> list[str]:
        """The catsHTM catalog harvester (``tom_catalogs``): nearest source → new target."""
        return [f"{self.name}.harvester.CatsHTMHarvester"]
