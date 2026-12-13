"""Where catsHTM query jobs run.

A backend is an *enqueue function* ``enqueue(job: dict) -> None`` that arranges for
:func:`tom_catshtm.jobs.run_query_job` to be called with ``job`` (a small JSON-serializable
dict), now or in a worker. ``None`` means "sync": run the query in the request.

``TASK_BACKEND`` (in ``settings.CATSHTM``):

- ``"auto"`` (default): ``"django_tasks"`` if ``django_tasks`` is installed (TOM 3.x),
  else ``"sync"``. Never picks dramatiq on its own, because a queue without a running
  worker would leave queries pending.
- ``"sync"``: run in the request. Fine for a local catalog copy (milliseconds per query).
- ``"django_tasks"``: TOM 3.x's background tasks (``TASKS`` setting, ``manage.py db_worker``).
- ``"dramatiq"``: TOM 2.x's background tasks (django-dramatiq, ``manage.py rundramatiq``).
- ``"dotted.path.to.enqueue"``: your own, e.g. Celery. See docs/background-tasks.md.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import lru_cache
from typing import Any, cast

from django.apps import apps
from django.utils.module_loading import import_string

from ..core import ConfigurationError

Enqueue = Callable[[dict[str, Any]], None]


def resolve_name(name: str) -> str:
    """Turn ``"auto"`` into a concrete backend name."""
    if name != "auto":
        return name
    return "django_tasks" if apps.is_installed("django_tasks") else "sync"


@lru_cache(maxsize=8)
def resolve(name: str) -> tuple[str, Enqueue | None]:
    """``(concrete name, enqueue function or None for sync)`` for a ``TASK_BACKEND`` value."""
    concrete = resolve_name(name)
    if concrete == "sync":
        return concrete, None
    if concrete == "django_tasks":
        if not apps.is_installed("django_tasks"):
            raise ConfigurationError("TASK_BACKEND 'django_tasks' needs 'django_tasks' installed")
        from .django_tasks import enqueue

        return concrete, enqueue
    if concrete == "dramatiq":
        if not apps.is_installed("django_dramatiq"):
            raise ConfigurationError(
                "TASK_BACKEND 'dramatiq' needs 'django_dramatiq' in INSTALLED_APPS"
            )
        from .dramatiq import enqueue

        return concrete, enqueue
    try:
        function = import_string(concrete)
    except ImportError as exc:
        raise ConfigurationError(f"TASK_BACKEND {concrete!r} could not be imported: {exc}") from exc
    if not callable(function):
        raise ConfigurationError(f"TASK_BACKEND {concrete!r} is not callable")
    return concrete, cast(Enqueue, function)
