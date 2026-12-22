"""Pages of the captive portal."""
import uuid

from django.conf import settings
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from . import services
from .forms import BuyPackageForm
from .models import Customer, Payment, Site, Subscription


@never_cache
def choose_package(request):
    """Show the packages (FR1). On submit, record a pending payment."""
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
        if checkout_id in request.session.get("checkout_ids", []):
            context["pin"] = services.recovery_pin(payment)

    return render(request, "portal/payment_status.html", context)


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
