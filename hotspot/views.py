"""Pages of the captive portal."""
import logging
import uuid

from django.conf import settings
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from . import access, services
from .forms import BuyPackageForm
from .models import Customer, Payment, Site, Subscription
from .router import RouterError

logger = logging.getLogger(__name__)


def is_payer(request, checkout_id):
    """True only in the browser that started this payment."""
    return checkout_id in request.session.get("checkout_ids", [])


def paid_but_not_used(request):
    """A package this browser paid for but never connected, e.g. the window was closed."""
    return Subscription.objects.select_related("payment").filter(
        payment__checkout_request_id__in=request.session.get("checkout_ids", []),
        status=Subscription.Status.ACTIVE,
        expires_at__gt=timezone.now(),
        device_sessions__isnull=True,
    ).order_by("-starts_at").first()


def reconnect_known_device(request):
    """Wi-Fi went off and on, same device: put it back online without asking anything."""
    ip = access.hotspot_ip(request)
    if ip is None:
        return None
    try:
        subscription = access.package_in_use(access.mac_for_ip(ip))
        if subscription:
            access.connect_device(subscription.pk, ip)
        return subscription
    except (RouterError, ValueError) as err:
        logger.warning("Could not reconnect %s: %s", ip, err)
        return None


@never_cache
def choose_package(request):
    """Show the packages (FR1). On submit, record a pending payment."""
    if request.method == "GET" and "new" not in request.GET:
        subscription = reconnect_known_device(request) or paid_but_not_used(request)
        if subscription:
            return redirect(
                "payment_status", checkout_id=subscription.payment.checkout_request_id
            )

    site = Site.objects.order_by("id").first()  # one hostel for now; see NFR11
    form = BuyPackageForm(request.POST or None, site=site)

    if request.method == "POST" and form.is_valid():
        package = form.cleaned_data["package"]
        with transaction.atomic():
            customer, _ = Customer.objects.get_or_create(
                phone_number=form.cleaned_data["phone_number"]
            )
            payment = Payment.objects.create(
                customer=customer,
                package=package,
                amount_kes=package.price_kes,  # from the database, never from the browser
                method=Payment.Method.SIMULATOR,
                checkout_request_id=f"SIM-{uuid.uuid4()}",
            )
        # Remember which browser started this payment: only it may see the PIN.
        request.session["checkout_ids"] = [
            *request.session.get("checkout_ids", []), payment.checkout_request_id
        ][-10:]
        return redirect("payment_status", checkout_id=payment.checkout_request_id)

    return render(request, "portal/choose_package.html", {
        "form": form,
        "packages": form.fields["package"].queryset,
    })


def connection_state(request, subscription):
    """Say where this package is being used, seen from the visitor's device."""
    ip = access.hotspot_ip(request)
    if ip is None:
        return "not_on_hotspot"
    session = subscription.device_sessions.filter(ended_at__isnull=True).first()
    if session is None:
        return "ready"
    return "online" if session.ip_address == ip else "other_device"


@never_cache
def payment_status(request, checkout_id):
    """Waiting page, then the PIN and time left once the payment is confirmed (FR4 to FR6)."""
    payment = get_object_or_404(
        Payment.objects.select_related("customer", "package"), checkout_request_id=checkout_id
    )
    services.expire_if_too_old(payment)
    context = {"payment": payment, "simulator": settings.PAYMENT_SIMULATOR}

    if payment.status == Payment.Status.SUCCESS:
        subscription = Subscription.objects.filter(payment=payment).first()
        context["subscription"] = subscription
        context["expired"] = subscription and subscription.expires_at <= timezone.now()
        context["is_payer"] = is_payer(request, checkout_id)
        if context["is_payer"]:
            context["pin"] = services.recovery_pin(payment)
        if subscription and not context["expired"]:
            context["connection"] = connection_state(request, subscription)

            context["router_problem"] = "retry" in request.GET

    return render(request, "portal/payment_status.html", context)


@require_POST
def go_online(request, checkout_id):
    """Put the payer's device online (FR3), after they have seen their PIN.

    Phones close the sign-in window as soon as the internet works, so connecting any
    earlier would hide the PIN before anyone could read it.
    """
    payment = get_object_or_404(
        Payment, checkout_request_id=checkout_id, status=Payment.Status.SUCCESS
    )
    ip = access.hotspot_ip(request)
    status_url = reverse("payment_status", args=[checkout_id])
    if ip is None or not is_payer(request, checkout_id):
        return redirect(status_url)
    if connection_state(request, payment.subscription) == "ready":
        try:
            access.connect_device(payment.subscription.pk, ip)
        except (RouterError, ValueError) as err:
            logger.error("Paid but not connected, payment %s: %s", payment.pk, err)
            return redirect(status_url + "?retry=1")
    return redirect(status_url)


@require_POST
def cancel_payment(request, checkout_id):
    """Cancel a payment, but only while it is still pending."""
    payment = get_object_or_404(Payment, checkout_request_id=checkout_id)
    services.close_pending_payment(payment.pk, Payment.Status.CANCELLED)
    return redirect("payment_status", checkout_id=checkout_id)


@require_POST
def simulate_payment(request, checkout_id):
    """Pretend to be M-Pesa, for testing and demonstrations (FR20)."""
    if not settings.PAYMENT_SIMULATOR:
        raise Http404("The payment simulator is switched off.")
    payment = get_object_or_404(
        Payment, checkout_request_id=checkout_id, method=Payment.Method.SIMULATOR
    )
    if payment.status == Payment.Status.PENDING:
        if request.POST.get("result") == "success":
            services.confirm_payment(payment.pk, services.simulated_receipt())
        else:
            services.close_pending_payment(payment.pk, Payment.Status.FAILED)
    return redirect("payment_status", checkout_id=checkout_id)
