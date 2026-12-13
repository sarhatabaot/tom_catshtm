"""Minimal Django settings for the plugin's test suite.

Kept portable across tomtoolkit 2.22 and 3.x. TOM's own apps are added when the
plugin's views and templates need them (milestone M2).
"""

SECRET_KEY = "tests-only-not-secret"
DEBUG = True
USE_TZ = True
TIME_ZONE = "UTC"

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "tom_catshtm",
]

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
