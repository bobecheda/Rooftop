"""Pages of the captive portal."""
import uuid

from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .forms import BuyPackageForm
from .models import Customer, Payment, Site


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
        return redirect("payment_status", checkout_id=payment.checkout_request_id)

    return render(request, "portal/choose_package.html", {
        "form": form,
        "packages": form.fields["package"].queryset,
    })


@never_cache
def payment_status(request, checkout_id):
    """Tell the student what is happening with their payment."""
    payment = get_object_or_404(
        Payment.objects.select_related("customer", "package"), checkout_request_id=checkout_id
    )
    return render(request, "portal/payment_status.html", {"payment": payment})


@require_POST
def cancel_payment(request, checkout_id):
    """Cancel a payment, but only while it is still pending."""
    payment = get_object_or_404(Payment, checkout_request_id=checkout_id)
    Payment.objects.filter(pk=payment.pk, status=Payment.Status.PENDING).update(
        status=Payment.Status.CANCELLED
    )
    return redirect("payment_status", checkout_id=checkout_id)
