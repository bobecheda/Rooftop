"""Top-level web addresses: the admin site, and everything else goes to the portal."""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("hotspot.urls")),
]
