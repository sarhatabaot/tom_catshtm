"""URLs of the plugin, namespace ``tom_catshtm``.

On TOM 2.x, add ``path("catshtm/", include("tom_catshtm.urls"))`` to your TOM's urls.py.
"""

from django.urls import path

from . import views

app_name = "tom_catshtm"

urlpatterns = [
    path("", views.ConeSearchView.as_view(), name="cone-search"),
    path("results/", views.ConeResultsView.as_view(), name="cone-results"),
    path("target/<int:pk>/", views.TargetCrossmatchView.as_view(), name="target-crossmatch"),
]
