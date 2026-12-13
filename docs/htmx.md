# HTMX with tom_catshtm

TOM Toolkit loads [htmx](https://htmx.org) on every page (`tom_common/base.html`, on both 2.x and 3.x), so the plugin's endpoints return **HTML partials** that HTMX swaps into the page. A page never waits for a catalog: each section loads on its own, and if the query runs in a worker the partial polls until the result is ready.

## Endpoints

All of them need a logged-in user. Add `?format=json` (or send `Accept: application/json` without `HX-Request`) for JSON. Programs should use the same JSON from the REST API instead: `/api/catshtm/cone/` and `/api/catshtm/targets/<pk>/` (see the README).

TOM mounts these at `catshtm/` through the app's `include_url_paths`, on TOM 2.22 and 3.x.

| URL name (`tom_catshtm:`…) | Path | Query string |
|---|---|---|
| `cone-search` | `catshtm/` | page with a form; `ra`, `dec`, `catalog`, `radius` show results without JavaScript |
| `cone-results` | `catshtm/results/` | `ra`, `dec` (deg), optional `catalog` (one of `CATSHTM["CATALOGS"]`; default the first), optional `radius` (arcsec) |
| `target-crossmatch` | `catshtm/target/<pk>/` | optional `catalog`, `radius`; requires permission to view the target |

A partial is one of three states, and its root element always carries a class you can style or test for:

| State | Root element | Notes |
|---|---|---|
| pending | `div.catshtm-results.catshtm-pending` | `hx-get` = its own URL, `hx-trigger="load delay:<POLL_INTERVAL>s"`, `hx-swap="outerHTML"`: replaces itself with the next state |
| error | `div.catshtm-results.catshtm-error.alert` | message for the user (invalid query, catalog not found or unavailable, no permission) |
| done | `div.catshtm-results.catshtm-done` | summary line and a table: distance, RA, Dec, then named catalog columns |

HTML partials are always **status 200**, even for errors, because HTMX doesn't swap 4xx/5xx responses by default. JSON uses real status codes: 200 for done, 202 for pending, 400 invalid, 403 forbidden, 404 catalog not found, and 503 unavailable.

## Example 1: the target panel (TOM 2.x and 3.x)

In your TOM's `templates/tom_targets/target_detail.html` (CAST already overrides it):

```django
{% load catshtm_tags %}
...
{% catshtm_crossmatch object %}
```

This renders a card with one HTMX slot per configured catalog:

```html
<div class="catshtm-slot" hx-get="/catshtm/target/42/?catalog=GLADEplus" hx-trigger="load" hx-swap="innerHTML">
  …Loading…
</div>
```

Show only some catalogs with `{% catshtm_crossmatch object "GLADEplus" %}`.

## Example 2: a results slot anywhere

Any element can load results. For example, a "Find host" button on a candidate row:

```django
<button class="btn btn-sm btn-outline-secondary"
        hx-get="{% url 'tom_catshtm:cone-results' %}?ra={{ c.ra }}&dec={{ c.dec }}&catalog=GLADEplus&radius=30"
        hx-target="#host-{{ c.pk }}" hx-swap="innerHTML">
  Find host
</button>
<div id="host-{{ c.pk }}"></div>
```

`hx-swap="innerHTML"` on the outer target matters: the pending partial replaces *itself* (`outerHTML`) while it polls, so the slot you own stays in place.

## Example 3: load when scrolled into view (as the TOM 3.x tab does)

On long lists, query only the rows the user actually sees:

```django
<td hx-get="{% url 'tom_catshtm:target-crossmatch' target.pk %}?catalog=GLADEplus"
    hx-trigger="revealed" hx-swap="innerHTML">…</td>
```

## Example 4: your own template for the results

The view's context builder is public, so a view of your own can render a different template:

```python
from django.shortcuts import render
from tom_catshtm.jobs import Query, request_query
from tom_catshtm.views import results_context, results_url


def host_badge(request, ra, dec):
    query = Query.build(ra, dec, "GLADEplus", 30)
    context = results_context(request_query(query), query, request.get_full_path())
    return render(request, "myapp/host_badge.html", context)
```

In `myapp/host_badge.html`, keep the polling attributes while `outcome.status == "pending"`:

```django
{% if outcome.status == "pending" %}
  <span hx-get="{{ poll_url }}" hx-trigger="load delay:{{ poll_interval }}s" hx-swap="outerHTML">…</span>
{% elif outcome.status == "done" and outcome.match.nearest %}
  <span>PGC {{ outcome.match.nearest.columns.pgc|floatformat:0 }}, z={{ outcome.match.nearest.columns.z_helio }}</span>
{% else %}
  <span class="text-muted">no host</span>
{% endif %}
```

## Example 5: JSON from JavaScript or another service

```sh
curl -b sessionid=… 'https://tom.example/catshtm/results/?ra=197.448776&dec=-23.383831&catalog=GLADEplus&format=json'
```

```json
{"status": "done",
 "result": {"catalog": "GLADEplus", "ra": 197.448776, "dec": -23.383831, "radius_arcsec": 30.0,
            "n_within": 1, "units": {"ra": "deg", "dec": "deg", "pgc": "", ...},
            "sources": [{"ra": 197.448776, "dec": -23.383831, "distance_arcsec": 0.0,
                         "columns": {"pgc": 45657.0, "z_helio": 0.00968, "d_l": 41.00982, ...}}]}}
```

A `202` with `{"status": "pending", "waited_seconds": …}` means "ask again shortly".

## Notes

- **Permissions:** in a TOM, TOM's `Raise403Middleware` turns 403s outside `/api/` into a redirect to the login page. The target endpoint therefore answers HTMX requests itself with an error partial (status 200), so a login page is never swapped into a slot. Plain and JSON requests get TOM's usual redirect. On TOM 3.x the REST API under `/api/` returns real 403s; TOM 2.22 redirects those too.
- **No JavaScript:** the cone-search page works as a plain GET form. The target panel shows a JSON link in `<noscript>`.
- **Bootstrap:** the partials only use classes that exist in both Bootstrap 4 (TOM 2.x) and Bootstrap 5 (TOM 3.x).
