"""The results-cache flow shared by every task backend."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from django.core.cache import caches

from tests.conftest import SynthCatalog
from tom_catshtm import jobs
from tom_catshtm.conf import get_settings
from tom_catshtm.core import InvalidQuery
from tom_catshtm.jobs import Outcome, Query, request_query, run_query_job

pytestmark = pytest.mark.usefixtures("catshtm_settings")

QUEUED: list[dict[str, Any]] = []


def fake_enqueue(job: dict[str, Any]) -> None:
    """A TASK_BACKEND that only records jobs, like a queue with no worker yet."""
    QUEUED.append(job)


def failing_enqueue(job: dict[str, Any]) -> None:
    raise ConnectionError("broker is down")


@pytest.fixture(autouse=True)
def _clear_queue() -> None:
    QUEUED.clear()


@pytest.fixture
def queued(set_catshtm: Callable[..., None]) -> list[dict[str, Any]]:
    set_catshtm(TASK_BACKEND="tests.web.test_jobs.fake_enqueue")
    return QUEUED


@pytest.fixture
def count_searches(monkeypatch: pytest.MonkeyPatch) -> list[Query]:
    """Count real catalog searches made through jobs.execute."""
    calls: list[Query] = []
    original = jobs.execute

    def counting(query: Query, plugin_settings: Any = None) -> Outcome:
        calls.append(query)
        return original(query, plugin_settings)

    monkeypatch.setattr(jobs, "execute", counting)
    return calls


def test_build_applies_defaults_and_rounds(synth_catalog: SynthCatalog) -> None:
    query = Query.build(10.123456789123, -0.5)
    assert query == Query("SYNTH", 10.1234568, -0.5, 30.0)


@pytest.mark.parametrize(
    ("ra", "dec", "catalog", "radius"),
    [(400, 0, None, None), (10, None, None, None), (10, 0, "../x", None), (10, 0, None, 1e6)],
)
def test_build_rejects_invalid(ra: Any, dec: Any, catalog: Any, radius: Any) -> None:
    with pytest.raises(InvalidQuery):
        Query.build(ra, dec, catalog, radius)


def test_job_round_trip() -> None:
    query = Query.build(10.5, 0.0)
    assert Query.from_job(query.to_job()) == query
    with pytest.raises(InvalidQuery):
        Query.from_job({**query.to_job(), "v": 99})


def test_cache_key_depends_on_locations(set_catshtm: Callable[..., None], tmp_path: Any) -> None:
    query = Query.build(10.5, 0.0)
    key = query.cache_key(get_settings())
    assert key == query.cache_key(get_settings())
    set_catshtm(LOCATIONS=[str(tmp_path)])
    assert query.cache_key(get_settings()) != key


def test_sync_runs_once_then_serves_cache(count_searches: list[Query]) -> None:
    query = Query.build(10.5, 0.0)
    first = request_query(query)
    second = request_query(query)
    assert first.status == second.status == "done"
    assert second.match is not None and second.match.n_within == 2
    assert len(count_searches) == 1


def test_errors_are_cached_briefly(set_catshtm: Callable[..., None], tmp_path: Any) -> None:
    set_catshtm(LOCATIONS=[str(tmp_path)], ERROR_TTL=60)
    outcome = request_query(Query.build(10.5, 0.0))
    assert outcome.status == "error"
    assert outcome.error_kind == "not_found"
    assert jobs.cached_outcome(Query.build(10.5, 0.0)) == outcome


def test_queued_job_is_sent_once(queued: list[dict[str, Any]]) -> None:
    query = Query.build(10.5, 0.0)
    first = request_query(query)
    second = request_query(query)
    assert first.status == second.status == "pending"
    assert first.queued_at is not None
    assert queued == [query.to_job()]


def test_worker_result_reaches_next_poll(queued: list[dict[str, Any]]) -> None:
    query = Query.build(10.5, 0.0)
    assert request_query(query).status == "pending"
    run_query_job(queued[0])  # what the worker does
    outcome = request_query(query)
    assert outcome.status == "done"
    assert outcome.match is not None and outcome.match.nearest is not None
    assert outcome.match.nearest.get("pgc") == 1.0
    assert len(queued) == 1


def test_lost_job_is_requeued_after_pending_ttl(queued: list[dict[str, Any]]) -> None:
    query = Query.build(10.5, 0.0)
    request_query(query)
    caches["default"].delete(query.cache_key(get_settings()))  # the pending marker expired
    request_query(query)
    assert len(queued) == 2


def test_enqueue_failure_is_an_error_and_not_stuck(set_catshtm: Callable[..., None]) -> None:
    set_catshtm(TASK_BACKEND="tests.web.test_jobs.failing_enqueue")
    query = Query.build(10.5, 0.0)
    outcome = request_query(query)
    assert outcome.status == "error"
    assert outcome.error_kind == "unavailable"
    assert "broker is down" in (outcome.message or "")
    assert jobs.cached_outcome(query) is None  # the next request tries again


def test_malformed_job_is_dropped() -> None:
    run_query_job({"v": 1, "catalog": "SYNTH"})  # logs, doesn't raise


def test_unexpected_worker_error_is_recorded_and_raised(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(*args: Any, **kwargs: Any) -> Any:
        raise KeyError("bug")

    monkeypatch.setattr(jobs.CatsHTMService, "cone_search", broken)
    query = Query.build(10.5, 0.0)
    with pytest.raises(KeyError):
        run_query_job(query.to_job())
    outcome = jobs.cached_outcome(query)
    assert outcome is not None
    assert (outcome.status, outcome.error_kind) == ("error", "internal")


def test_outcome_json_shapes() -> None:
    done = request_query(Query.build(10.5, 0.0))
    data = done.to_json()
    assert data["status"] == "done"
    assert data["result"]["n_within"] == 2
    pending = Outcome(status="pending", queued_at=0.0)
    assert pending.to_json()["status"] == "pending"
    assert pending.to_json()["waited_seconds"] > 0
    error = Outcome(status="error", error_kind="invalid", message="bad")
    assert error.to_json() == {"status": "error", "error": {"kind": "invalid", "message": "bad"}}
