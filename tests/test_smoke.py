from django.apps import apps


def test_app_is_registered() -> None:
    config = apps.get_app_config("tom_catshtm")
    assert config.name == "tom_catshtm"


def test_dependencies_import() -> None:
    import catsHTM
    import tom_common

    assert catsHTM.__version__ != "0+unknown"
    assert tom_common is not None
