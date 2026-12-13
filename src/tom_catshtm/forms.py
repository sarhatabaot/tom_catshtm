from __future__ import annotations

from typing import Any

from django import forms

from .conf import get_settings


class ConeSearchForm(forms.Form):
    """A cone search on one of the configured catalogs. Used with GET."""

    ra = forms.FloatField(
        label="RA (deg)", min_value=0.0, max_value=360.0, widget=forms.NumberInput({"step": "any"})
    )
    dec = forms.FloatField(
        label="Dec (deg)",
        min_value=-90.0,
        max_value=90.0,
        widget=forms.NumberInput({"step": "any"}),
    )
    catalog = forms.ChoiceField(label="Catalog", required=False)  # empty: the default
    radius = forms.FloatField(
        label="Radius (arcsec)",
        required=False,
        min_value=0.0,
        widget=forms.NumberInput({"step": "any"}),
        help_text="Leave empty for the catalog's default radius.",
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        plugin_settings = get_settings()
        catalogs = plugin_settings.core.catalogs
        catalog_field = self.fields["catalog"]
        assert isinstance(catalog_field, forms.ChoiceField)
        catalog_field.choices = [(name, f"{name} ({r:g}″)") for name, r in catalogs.items()]
        catalog_field.initial = plugin_settings.core.default_catalog
        self.fields["radius"].validators.append(_MaxRadius(plugin_settings.core.max_radius_arcsec))
        for field in self.fields.values():
            css = "form-control"
            field.widget.attrs["class"] = f"{field.widget.attrs.get('class', '')} {css}".strip()

    def clean_radius(self) -> float | None:
        radius = self.cleaned_data.get("radius")
        if radius is not None and radius <= 0:
            raise forms.ValidationError("The radius must be positive.")
        return radius


class TargetCrossmatchForm(forms.Form):
    """Which configured catalog (and optional radius) to search around a target."""

    catalog = forms.ChoiceField(required=False)
    radius = forms.FloatField(required=False, min_value=0.0)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        plugin_settings = get_settings()
        catalog_field = self.fields["catalog"]
        assert isinstance(catalog_field, forms.ChoiceField)
        catalog_field.choices = [(name, name) for name in plugin_settings.core.catalogs]
        self.fields["radius"].validators.append(_MaxRadius(plugin_settings.core.max_radius_arcsec))

    def clean_radius(self) -> float | None:
        radius = self.cleaned_data.get("radius")
        if radius is not None and radius <= 0:
            raise forms.ValidationError("The radius must be positive.")
        return radius


class _MaxRadius:
    def __init__(self, maximum: float) -> None:
        self.maximum = maximum

    def __call__(self, value: float | None) -> None:
        if value is not None and value > self.maximum:
            raise forms.ValidationError(f"The radius can be at most {self.maximum:g} arcsec.")
