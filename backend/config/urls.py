from django.urls import include, path

urlpatterns = [
    path("api/", include("claims.urls")),
]
