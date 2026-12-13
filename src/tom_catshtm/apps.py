from django.apps import AppConfig


class TomCatshtmConfig(AppConfig):
    """Django app for the catsHTM TOM plugin.

    TOM Toolkit 3.x integration points (``target_detail_tabs``, ``include_url_paths``,
    ``data_services``, ``harvester_classes``) are added here in M3. TOM 2.x ignores them
    and uses the ``{% catshtm_crossmatch target %}`` tag and a manual URL include instead.
    """

    name = "tom_catshtm"
    verbose_name = "catsHTM catalogs"

    def ready(self) -> None:
        from . import checks  # noqa: F401  (registers the system checks)
