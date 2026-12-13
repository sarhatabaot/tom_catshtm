from __future__ import annotations

import importlib.util
from collections.abc import Callable
from typing import Any

import pytest

from tom_catshtm import backends
from tom_catshtm.core import ConfigurationError
from tom_catshtm.jobs import Query, cached_outcome, request_query

HAS_DRAMATIQ = importlib.util.find_spec("dramatiq") is not None


def test_sync() -> None:
    assert backends.resolve("sync") == ("sync", None)


def test_auto_prefers_django_tasks_when_installed(settings: Any) -> None:
    expected = "django_tasks" if "django_tasks" in settings.INSTALLED_APPS else "sync"
    assert backends.resolve_name("auto") == expected


def test_auto_never_picks_dramatiq(settings: Any) -> None:
    settings.INSTALLED_APPS = [a for a in settings.INSTALLED_APPS if a != "django_tasks"]
    assert backends.resolve_name("auto") == "sync"


def test_dotted_path() -> None:
    name, enqueue = backends.resolve("tests.web.test_jobs.fake_enqueue")
    assert name == "tests.web.test_jobs.fake_enqueue"
    assert callable(enqueue)


@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("no.such.module.enqueue", "could not be imported"),
        ("tests.web.test_backends.NOT_CALLABLE", "not callable"),
        ("dramatiq", "django_dramatiq"),
    ],
)
def test_misconfigured(value: str, message: str) -> None:
    with pytest.raises(ConfigurationError, match=message):
        backends.resolve(value)


NOT_CALLABLE = 42


def test_django_tasks_needs_the_app(settings: Any) -> None:
    settings.INSTALLED_APPS = [a for a in settings.INSTALLED_APPS if a != "django_tasks"]
    with pytest.raises(ConfigurationError, match="django_tasks"):
        backends.resolve("django_tasks")


@pytest.mark.usefixtures("db")
def test_django_tasks_immediate_backend_runs_the_job(
    set_catshtm: Callable[..., None], settings: Any
) -> None:
    if "django_tasks" not in settings.INSTALLED_APPS:
        pytest.skip("django-tasks is part of TOM 3.x")
    set_catshtm(TASK_BACKEND="django_tasks")
    query = Query.build(10.5, 0.0)
    outcome = request_query(query)  # ImmediateBackend runs inside enqueue
    assert outcome.status == "done"
    assert outcome.match is not None and outcome.match.n_within == 2


@pytest.mark.skipif(not HAS_DRAMATIQ, reason="dramatiq is part of TOM 2.x")
def test_dramatiq_backend_runs_the_job_on_a_stub_broker(
    set_catshtm: Callable[..., None], settings: Any
) -> None:
    import dramatiq  # pyright: ignore[reportMissingImports]

    # As a TOM 2.x project configures django-dramatiq, but with an in-memory broker.
    settings.DRAMATIQ_BROKER = {
        "BROKER": "dramatiq.brokers.stub.StubBroker",
        "OPTIONS": {},
        "MIDDLEWARE": ["dramatiq.middleware.TimeLimit", "dramatiq.middleware.Retries"],
    }
    settings.INSTALLED_APPS = [*settings.INSTALLED_APPS, "django_dramatiq"]
    set_catshtm(TASK_BACKEND="dramatiq")
    broker = dramatiq.get_broker()
    from tom_catshtm.backends import dramatiq as dramatiq_backend

    actor: Any = dramatiq_backend.run_catshtm_job
    actor.broker = broker
    broker.declare_actor(actor)

    query = Query.build(10.5, 0.0)
    assert request_query(query).status == "pending"
    worker = dramatiq.Worker(broker, worker_timeout=100)
    worker.start()
    try:
        broker.join(actor.queue_name, fail_fast=True)
        worker.join()
    finally:
        worker.stop()
    outcome = cached_outcome(query)
    assert outcome is not None and outcome.status == "done"
