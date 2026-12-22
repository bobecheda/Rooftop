"""Keeps students away from the operator's side of the website."""
from django.http import HttpResponseNotFound

from .access import hotspot_ip


class HideAdminFromHotspot:
    """Devices on the student hotspot get "not found" for every admin page (NFR4)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith("/admin") and hotspot_ip(request):
            return HttpResponseNotFound("Not found")
        return self.get_response(request)
