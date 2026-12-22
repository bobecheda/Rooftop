"""Web addresses of the captive portal."""
from django.urls import path

from . import views

urlpatterns = [
    path("", views.choose_package, name="choose_package"),
    path("payment/<str:checkout_id>/", views.payment_status, name="payment_status"),
    path("payment/<str:checkout_id>/cancel/", views.cancel_payment, name="cancel_payment"),
    path("payment/<str:checkout_id>/simulate/", views.simulate_payment, name="simulate_payment"),
    path("payment/<str:checkout_id>/connect/", views.go_online, name="go_online"),
]
