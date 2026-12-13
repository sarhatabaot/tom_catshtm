"""Task modules that workers discover.

django-dramatiq imports ``<app>.tasks`` for every installed app when ``rundramatiq``
starts; importing the dramatiq backend here registers its actor. django-tasks finds
tasks by their dotted path and needs nothing here.
"""

from django.apps import apps

if apps.is_installed("django_dramatiq"):
    from .backends.dramatiq import run_catshtm_job  # noqa: F401
