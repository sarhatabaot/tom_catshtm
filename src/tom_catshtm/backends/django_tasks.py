"""django-tasks backend (TOM 3.x). The worker is ``./manage.py db_worker``.

With TOM 3.x's default ``TASKS`` (``ImmediateBackend``) the job runs inside ``enqueue``,
i.e. synchronously; switch ``TASKS`` to the database backend to run it in the worker.
"""

from __future__ import annotations

from typing import Any

from django_tasks import task

from ..jobs import run_query_job


# The job reads catalogs, not rows written by the request, so it need not wait for a
# transaction commit (django-tasks' default would defer it inside ATOMIC_REQUESTS).
@task(enqueue_on_commit=False)
def run_catshtm_job(job: dict[str, Any]) -> None:
    """Run one catsHTM query job and store its outcome in the results cache."""
    run_query_job(job)


def enqueue(job: dict[str, Any]) -> None:
    run_catshtm_job.enqueue(job)
