"""catsHTM as a TOM 3.x DataService: cone search a catalog, create targets from sources.

Registered by ``TomCatshtmConfig.data_services``. Only imported by TOM 3.x's
``tom_dataservices`` (TOM 2.x never loads this module).

TOM's query page runs ``query_targets`` inside the request, so this service queries the
catalog directly (not through ``TASK_BACKEND``). For a slow first download from a server,
use the plugin's own HTMX pages, which never block.
"""

from __future__ import annotations

from typing import Any

from django import forms
from tom_dataservices.dataservices import (  # pyright: ignore[reportMissingImports]
    DataService,
    QueryServiceError,
)
from tom_dataservices.forms import BaseQueryForm  # pyright: ignore[reportMissingImports]
from tom_targets.models import Target

from . import __version__
from .conf import get_settings
from .core import CatsHTMPluginError, CatsHTMService, InvalidQuery
from .jobs import Query
from .presenters import named_columns, source_name


class CatsHTMQueryForm(BaseQueryForm):
    """Cone-search form shown on TOM's DataService query page."""

    ra = forms.FloatField(label="RA (deg)", min_value=0.0, max_value=360.0)
    dec = forms.FloatField(label="Dec (deg)", min_value=-90.0, max_value=90.0)
    catalog = forms.ChoiceField(label="Catalog")
    radius = forms.FloatField(
        label="Radius (arcsec)",
        required=False,
        min_value=0.0,
        help_text="Leave empty for the catalog's default radius.",
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        plugin_settings = get_settings()
        catalog_field = self.fields["catalog"]
        assert isinstance(catalog_field, forms.ChoiceField)
        catalog_field.choices = [
            (name, f"{name} ({radius:g}″)")
            for name, radius in plugin_settings.core.catalogs.items()
        ]
        catalog_field.initial = plugin_settings.core.default_catalog


class CatsHTMDataService(DataService):
    """Sources of a catsHTM catalog within a radius of a position, as candidate targets."""

    name = "catsHTM"
    verbose_name = "catsHTM catalogs"
    info_url = "https://github.com/sarhatabaot/catsHTM"
    app_link = "https://github.com/sarhatabaot/tom_catshtm"
    app_version = __version__
    service_notes = (
        "Cone search in the catalogs configured in CATSHTM['CATALOGS']. Each source can "
        "become a target named after its catalog and position; its named catalog columns "
        "are saved as target extras."
    )

    @classmethod
    def configuration(cls) -> dict[str, Any]:
        """Configured through ``settings.CATSHTM``, not ``DATA_SERVICES``."""
        core = get_settings().core
        return {"locations": list(core.locations), "catalogs": dict(core.catalogs)}

    @classmethod
    def get_form_class(cls) -> type[CatsHTMQueryForm]:
        return CatsHTMQueryForm

    def build_query_parameters(self, parameters: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
        """Validate the form data into ``{catalog, ra, dec, radius_arcsec}``."""
        try:
            query = Query.build(
                parameters.get("ra"),
                parameters.get("dec"),
                parameters.get("catalog") or None,
                parameters.get("radius") or None,
            )
        except InvalidQuery as exc:
            raise QueryServiceError(str(exc)) from exc
        self.query_parameters = {
            "catalog": query.catalog,
            "ra": query.ra,
            "dec": query.dec,
            "radius_arcsec": query.radius_arcsec,
        }
        return self.query_parameters

    def query_service(self, query_parameters: dict[str, Any], **kwargs: Any) -> Any:
        """Run the cone search; plugin errors become ``QueryServiceError`` for TOM's page."""
        service = CatsHTMService(get_settings().core)
        try:
            match = service.cone_search(
                query_parameters["ra"],
                query_parameters["dec"],
                query_parameters["catalog"],
                query_parameters["radius_arcsec"],
            )
        except CatsHTMPluginError as exc:
            raise QueryServiceError(str(exc)) from exc
        self.query_results = match
        return match

    def query_targets(
        self, query_parameters: dict[str, Any], **kwargs: Any
    ) -> list[dict[str, Any]]:
        """One row per source, nearest first: name, position, distance and named columns."""
        match = self.query_service(query_parameters, **kwargs)
        return [
            {
                "name": source_name(source.catalog, source.ra, source.dec),
                "catalog": source.catalog,
                "ra": round(source.ra, 7),
                "dec": round(source.dec, 7),
                "distance_arcsec": round(source.distance_arcsec, 3),
                **named_columns(source),
            }
            for source in match.sources
        ]

    def create_target_from_query(self, target_result: dict[str, Any], **kwargs: Any) -> Any:
        """An unsaved sidereal target at the source's position."""
        return Target(
            name=target_result["name"],
            type="SIDEREAL",
            ra=target_result["ra"],
            dec=target_result["dec"],
        )

    def create_target_extras_from_query(
        self, query_results: dict[str, Any], **kwargs: Any
    ) -> dict[str, Any]:
        """Named catalog columns as extras, e.g. ``{"GLADEplus.z_helio": 0.00968}``."""
        skip = {"name", "catalog", "ra", "dec", "distance_arcsec", "id", "reduced_datums"}
        catalog = query_results["catalog"]
        return {
            f"{catalog}.{key}": value
            for key, value in query_results.items()
            if key not in skip and value is not None
        }
