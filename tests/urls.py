"""TOM's own URLconf: it mounts tom_catshtm through ``include_url_paths`` (TOM 2.22 and 3.x)
and its REST API through the shared router, exactly as in a real TOM."""

from django.urls import include, path

urlpatterns = [path("", include("tom_common.urls"))]
