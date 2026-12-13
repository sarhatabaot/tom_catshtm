"""dramatiq backend (TOM 2.x / django-dramatiq). The worker is ``./manage.py rundramatiq``.

django-dramatiq finds this actor through :mod:`tom_catshtm.tasks`.
"""

from __future__ import annotations

from typing import Any

import dramatiq  # pyright: ignore[reportMissingImports]

from ..jobs import run_query_job


# No retries: failures are stored as error outcomes, and the next poll after ERROR_TTL
# queues a fresh job. The time limit covers slow first downloads from a mirror.
@dramatiq.actor(max_retries=0, time_limit=15 * 60 * 1000)
def run_catshtm_job(job: dict[str, Any]) -> None:
    """Run one catsHTM query job and store its outcome in the results cache."""
    run_query_job(job)


def enqueue(job: dict[str, Any]) -> None:
    run_catshtm_job.send(job)  # pyright: ignore[reportFunctionMemberAccess]
