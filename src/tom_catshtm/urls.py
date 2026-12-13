"""URLs of the plugin, namespace ``tom_catshtm``.

TOM 2.22 and 3.x mount these at ``/catshtm/`` through ``TomCatshtmConfig.include_url_paths``;
don't also include them in your TOM's urls.py. TOM also imports this module to collect
REST API routes, so the API viewsets are registered on its shared router here.
"""

from django.urls import path
from tom_common.api_router import SharedAPIRootRouter

from . import api, views

app_name = "tom_catshtm"

router = SharedAPIRootRouter()
router.register(r"catshtm/cone", api.ConeSearchViewSet, "catshtm-cone")
router.register(r"catshtm/targets", api.TargetCrossmatchViewSet, "catshtm-targets")

urlpatterns = [
    path("", views.ConeSearchView.as_view(), name="cone-search"),
    path("results/", views.ConeResultsView.as_view(), name="cone-results"),
    path("target/<int:pk>/", views.TargetCrossmatchView.as_view(), name="target-crossmatch"),
]
