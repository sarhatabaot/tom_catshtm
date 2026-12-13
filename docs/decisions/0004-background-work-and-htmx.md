# ADR 0004: Background work through a shared results cache, and HTMX partials

- Status: Accepted
- Date: 2026-12-13

## Context
A catsHTM query can be slow the first time it reads from the default wao-data server (index plus trixel downloads, up to 120 s per file with retries). It's fast against a local copy such as CAST's euclid mount. TOM 2.x uses dramatiq (django-dramatiq), and TOM 3.x uses django-tasks (the backport of Django 6's `django.tasks`). Both lines ship htmx and django-htmx, and default to a file-based cache. Users asked for HTMX responses and for a way to offload work, possibly with Celery.

## Decision
- Pages never run catalog queries. They contain HTMX slots that load HTML partials from results endpoints.
- A results endpoint returns at once: a cached result, a cached error, or a *pending* partial that polls itself (`hx-trigger="load delay:Ns"`, `hx-swap="outerHTML"`).
- Results move from workers to web processes through the **Django cache** (`RESULTS_CACHE`) under a key derived from the query and the catalog locations. `cache.add` of a pending marker ensures one job per query.
- `TASK_BACKEND` is pluggable: `sync`, `django_tasks`, `dramatiq`, or a dotted path to an enqueue function (for Celery and others). `auto` picks django-tasks when installed (TOM 3.x), else sync, and never dramatiq.
- Recommended: django-tasks on TOM 3.x; dramatiq on TOM 2.x when its worker runs; sync for local catalog copies.

## Alternatives considered
- **Backend task-result APIs** (django-tasks `get_result`, dramatiq's Results middleware, Celery's result backend): each works differently, and dramatiq's needs extra middleware. The cache works the same for all.
- **A database model for results:** adds migrations and cleanup for data that is a cache.
- **Celery as the built-in queue:** not part of TOM's stack, and it would need a broker that TOMs don't run.
- **Plain `fetch` instead of HTMX:** TOM already ships HTMX, so declarative partials need no plugin JavaScript.

## Consequences
- With a queue, the cache must be shared between processes. A system check warns about `LocMemCache`/`DummyCache`.
- HTML partials return 200 even for errors, so HTMX swaps them. JSON uses real status codes.
- TOM's `Raise403Middleware` redirects 403s outside `/api/`, so the target endpoint answers HTMX permission errors itself. JSON clients that are refused are redirected to login (to revisit with an `/api/` route).
