# Running catsHTM queries in the background

## Recommendation

| Your TOM | Use | Why |
|---|---|---|
| **TOM 3.x** | **django-tasks** (`TASK_BACKEND: "auto"` or `"django_tasks"`) | TOM 3.x's own background-task system, and the backport of Django 6's built-in `django.tasks`. Nothing extra to install. |
| **TOM 2.x** (e.g. CAST) | **dramatiq** (`"dramatiq"`) if you already run a dramatiq worker; otherwise **`"sync"`** | dramatiq is what TOM 2.x ships and documents (django-dramatiq + Redis). |
| Any TOM with a local catalog copy only | `"sync"` is fine | A query against a local folder takes milliseconds. |
| Celery, RQ, Huey… | a dotted-path enqueue function | Supported through a few lines of your own code (below). Not recommended unless you already run it: it isn't part of TOM's stack. |

**Why bother?** With the default location (the wao-data server), the first query in a part of the sky downloads the catalog's index and a trixel file, about 20–30 MB. That's usually under a second, but catsHTM allows up to 120 s per file with retries. In `sync` mode that time is spent in a web worker. The page itself never waits, because the panel loads through HTMX ([htmx.md](htmx.md)), but the web worker is busy. A task backend moves the work to a worker process.

## How it works (every backend)

1. A results endpoint builds a query and looks in the **results cache** (`CATSHTM["RESULTS_CACHE"]`, default `"default"`).
2. A finished result or a recent error is returned immediately.
3. Otherwise:
   - **sync:** the query runs now, and its outcome is cached.
   - **queue:** a *pending* marker is added with `cache.add` (so each query is queued **once**, however many users or tabs ask), and a job is enqueued. The endpoint returns a pending partial that polls every `POLL_INTERVAL` seconds.
4. The worker calls `tom_catshtm.jobs.run_query_job(job)`, which runs the query and stores the outcome under the same key. The next poll shows it.

Errors are cached for `ERROR_TTL` seconds (default 60), then retried. A job whose worker died is re-queued after `PENDING_TTL` seconds (default 900). After 30 s pending, the partial asks whether a worker is running.

**The cache must be shared by the web and worker processes.** TOM's default (`FileBasedCache` in the temp folder) works on one host. Use Redis, Memcached or the database cache across hosts. `LocMemCache` doesn't work with a queue, and `manage.py check` warns about it (`tom_catshtm.W001`).

The job payload is a small JSON dict: `{"v": 1, "catalog": "GLADEplus", "ra": …, "dec": …, "radius_arcsec": …}`.

## django-tasks (TOM 3.x)

TOM 3.x installs `django_tasks` and defaults to its `ImmediateBackend`, which runs tasks inside `enqueue()`, i.e. synchronously. To use a worker:

```python
# settings.py
TASKS = {"default": {"BACKEND": "django_tasks.backends.database.DatabaseBackend"}}
CATSHTM = {"TASK_BACKEND": "auto"}  # picks django_tasks when it is installed
```

```sh
./manage.py db_worker
```

The task is `tom_catshtm.backends.django_tasks.run_catshtm_job`. It is declared with `enqueue_on_commit=False`, because it reads catalogs rather than rows written by the request.

## dramatiq (TOM 2.x)

With django-dramatiq set up as in TOM 2.x's "Running asynchronous tasks" docs (`django_dramatiq` in `INSTALLED_APPS`, `DRAMATIQ_BROKER` pointing at Redis):

```python
CATSHTM = {"TASK_BACKEND": "dramatiq"}
```

```sh
./manage.py rundramatiq
```

django-dramatiq discovers the actor through `tom_catshtm.tasks`. The actor has `max_retries=0` (failures are cached and retried by the next poll) and a 15-minute time limit. `"auto"` never chooses dramatiq by itself, so a TOM without a running dramatiq worker doesn't end up with queries stuck pending.

## Celery (or any other queue)

Point `TASK_BACKEND` at a function that takes the job dict and arranges for `run_query_job(job)` to run:

```python
# myproject/catshtm_celery.py
from celery import shared_task
from tom_catshtm.jobs import run_query_job


@shared_task(ignore_result=True, acks_late=True)
def catshtm_job(job):
    run_query_job(job)


def enqueue(job):
    catshtm_job.delay(job)
```

```python
CATSHTM = {"TASK_BACKEND": "myproject.catshtm_celery.enqueue"}
```

The same shape works for RQ (`queue.enqueue(run_query_job, job)`) or Huey.

## Running a query yourself

From any code, for example a management command or CAST's ingestion:

```python
from tom_catshtm.jobs import Query, request_query

outcome = request_query(Query.build(ra, dec, "GLADEplus", 30))  # uses TASK_BACKEND and the cache
```

Use `tom_catshtm.core.CatsHTMService` directly when you want the answer now, regardless of the task backend.
