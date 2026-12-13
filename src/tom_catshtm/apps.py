from django.apps import AppConfig


class TomCatshtmConfig(AppConfig):
    """Django app for the catsHTM TOM plugin.

    TOM Toolkit 3.x integration points (``target_detail_tabs``, ``include_url_paths``,
    ``data_services``, ``harvester_classes``) are added here in later milestones; TOM 2.x
    ignores them and uses the template tag and manual URL include instead.
    """

    name = "tom_catshtm"
    verbose_name = "catsHTM catalogs"
