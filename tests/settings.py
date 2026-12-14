"""Django settings for the test suite, for tomtoolkit 3.x and 2.x (2.22+).

TOM 3.x provides ``tom_common.default_settings``; for TOM 2.22 the apps and middleware
from its project template are listed here.
"""

from __future__ import annotations

import importlib.util
import tempfile

from django.conf.global_settings import AUTHENTICATION_BACKENDS as _DJANGO_AUTH_BACKENDS

try:
    from tom_common.default_settings import *  # noqa: F403  # pyright: ignore[reportWildcardImportFromLibrary]
    from tom_common.default_settings import (
        TOMTOOLKIT_AUTHENTICATION_BACKENDS,
        TOMTOOLKIT_INSTALLED_APPS,
        TOMTOOLKIT_MIDDLEWARE,
    )

    TOM_VERSION = 3
    INSTALLED_APPS = [*TOMTOOLKIT_INSTALLED_APPS, "tom_catshtm"]
    MIDDLEWARE = list(TOMTOOLKIT_MIDDLEWARE)
    AUTHENTICATION_BACKENDS = [
        *_DJANGO_AUTH_BACKENDS,  # ModelBackend, so tests can force_login
        *TOMTOOLKIT_AUTHENTICATION_BACKENDS,
    ]
    TASKS = {"default": {"BACKEND": "django_tasks.backends.immediate.ImmediateBackend"}}
    CRISPY_TEMPLATE_PACK = "bootstrap5"  # set by a generated TOM settings.py, not defaults
except ImportError:  # TOM 2.x
    TOM_VERSION = 2
    INSTALLED_APPS = [
        "django.contrib.admin",
        "django.contrib.auth",
        "django.contrib.contenttypes",
        "django.contrib.sessions",
        "django.contrib.messages",
        "django.contrib.staticfiles",
        "django.contrib.sites",
        "django_extensions",
        "guardian",
        "tom_common",
        "django_comments",
        "bootstrap4",
        "crispy_bootstrap4",
        "crispy_forms",
        "rest_framework",
        "rest_framework.authtoken",
        "django_filters",
        "django_gravatar",
        "django_htmx",
        "tom_targets",
        "tom_alerts",
        "tom_catalogs",
        "tom_observations",
        "tom_dataproducts",
        "tom_catshtm",
    ]
    MIDDLEWARE = [
        "django.middleware.security.SecurityMiddleware",
        "django.contrib.sessions.middleware.SessionMiddleware",
        "django.middleware.common.CommonMiddleware",
        "django.middleware.csrf.CsrfViewMiddleware",
        "django.contrib.auth.middleware.AuthenticationMiddleware",
        "django.contrib.messages.middleware.MessageMiddleware",
        "django.middleware.clickjacking.XFrameOptionsMiddleware",
        "django_htmx.middleware.HtmxMiddleware",
        "tom_common.middleware.Raise403Middleware",
        "tom_common.middleware.ExternalServiceMiddleware",
        "tom_common.middleware.AuthStrategyMiddleware",
    ]
    AUTHENTICATION_BACKENDS = [
        "django.contrib.auth.backends.ModelBackend",
        "guardian.backends.ObjectPermissionBackend",
    ]
    CRISPY_TEMPLATE_PACK = "bootstrap4"
    if importlib.util.find_spec("django_tasks") is not None:  # TOM 2.27+, as CAST uses it
        INSTALLED_APPS.insert(INSTALLED_APPS.index("guardian"), "django_tasks")
        TASKS = {"default": {"BACKEND": "django_tasks.backends.immediate.ImmediateBackend"}}

SECRET_KEY = "tests-only-not-secret"
DEBUG = True
USE_TZ = True
TIME_ZONE = "UTC"
SITE_ID = 1
ROOT_URLCONF = "tests.urls"
STATIC_URL = "/static/"
LOGIN_URL = "/accounts/login/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.filebased.FileBasedCache",
        "LOCATION": tempfile.mkdtemp(prefix="tom_catshtm_test_cache_"),
    }
}

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# Settings TOM's apps and templates read.
TOM_NAME = "Test TOM"
AUTH_STRATEGY = "LOCKED"
TARGET_PERMISSIONS_ONLY = True
EXTRA_FIELDS: list[dict[str, str]] = []
HOOKS: dict[str, str] = {}
TARGET_TYPE = "SIDEREAL"
TOM_FACILITY_CLASSES: list[str] = []
FACILITIES: dict[str, dict[str, str]] = {}

CATSHTM = {"CATALOGS": {"GLADEplus": 30}, "TASK_BACKEND": "sync"}
