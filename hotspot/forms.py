"""Forms shown on the captive portal."""
import re

from django import forms

from .models import Package


def normalise_phone(value):
    """Turn any usual way of writing a Kenyan mobile number into 2547XXXXXXXX or 2541XXXXXXXX."""
    digits = re.sub(r"[\s\-()+]", "", value)
    match = re.fullmatch(r"(?:254|0)?([71][0-9]{8})", digits)
    if not match:
        raise forms.ValidationError("Enter a valid phone number, for example 0712 345 678.")
    return "254" + match.group(1)


class BuyPackageForm(forms.Form):
    """Screen (a) of Figure 7.6: choose a package and enter the M-Pesa number."""

    package = forms.ModelChoiceField(
        queryset=Package.objects.none(),
        error_messages={
            "required": "Choose a package first.",
            "invalid_choice": "That package is no longer available. Choose another one.",
        },
    )
    phone_number = forms.CharField(
        max_length=20,
        error_messages={"required": "Enter the M-Pesa phone number that will pay."},
    )

    def __init__(self, *args, site, **kwargs):
        super().__init__(*args, **kwargs)
        # Only packages that are active at this hostel can be bought.
        self.fields["package"].queryset = Package.objects.filter(
            site=site, is_active=True
        ).order_by("price_kes")

    def clean_phone_number(self):
        return normalise_phone(self.cleaned_data["phone_number"])
