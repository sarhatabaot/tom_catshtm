from django.urls import include, path

urlpatterns = [
    path("catshtm/", include("tom_catshtm.urls")),
    path("", include("tom_common.urls")),
]
