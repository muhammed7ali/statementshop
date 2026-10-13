import re

from django import forms

INDIAN_STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat", "Haryana",
    "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur",
    "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana",
    "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
    "Andaman and Nicobar Islands", "Chandigarh", "Dadra and Nagar Haveli and Daman and Diu", "Delhi",
    "Jammu and Kashmir", "Ladakh", "Lakshadweep", "Puducherry",
]

FIELD = "sm-input"


def clean_indian_phone(value):
    digits = re.sub(r"[\s\-()]", "", value)
    digits = re.sub(r"^(\+91|91|0)", "", digits) if len(re.sub(r"\D", "", digits)) > 10 else digits
    if not re.fullmatch(r"[6-9]\d{9}", digits):
        raise forms.ValidationError("Enter a valid 10-digit Indian mobile number.")
    return digits


class CheckoutForm(forms.Form):
    email = forms.EmailField(label="Email", widget=forms.EmailInput(attrs={"class": FIELD, "autocomplete": "email"}))
    phone = forms.CharField(label="Mobile number", max_length=20, widget=forms.TextInput(attrs={"class": FIELD, "autocomplete": "tel", "inputmode": "tel"}))
    full_name = forms.CharField(label="Full name", max_length=150, widget=forms.TextInput(attrs={"class": FIELD, "autocomplete": "name"}))
    address_line1 = forms.CharField(label="Address", max_length=200, widget=forms.TextInput(attrs={"class": FIELD, "autocomplete": "address-line1"}))
    address_line2 = forms.CharField(label="Apartment, landmark, etc. (optional)", max_length=200, required=False, widget=forms.TextInput(attrs={"class": FIELD, "autocomplete": "address-line2"}))
    city = forms.CharField(label="City", max_length=80, widget=forms.TextInput(attrs={"class": FIELD, "autocomplete": "address-level2"}))
    state = forms.ChoiceField(label="State", choices=[("", "Select state")] + [(s, s) for s in INDIAN_STATES], widget=forms.Select(attrs={"class": FIELD, "autocomplete": "address-level1"}))
    pincode = forms.CharField(label="PIN code", max_length=6, widget=forms.TextInput(attrs={"class": FIELD, "autocomplete": "postal-code", "inputmode": "numeric"}))
    payment_method = forms.ChoiceField(label="Payment method", widget=forms.RadioSelect)

    def __init__(self, *args, methods=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["payment_method"].choices = [(str(v), label) for v, label in methods]
        if methods:
            self.fields["payment_method"].initial = str(methods[0][0])

    def clean_phone(self):
        return clean_indian_phone(self.cleaned_data["phone"])

    def clean_pincode(self):
        pin = self.cleaned_data["pincode"].strip()
        if not re.fullmatch(r"[1-9]\d{5}", pin):
            raise forms.ValidationError("Enter a valid 6-digit PIN code.")
        return pin

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()


class UpiReferenceForm(forms.Form):
    reference = forms.CharField(
        label="UPI transaction ID / UTR",
        min_length=8,
        max_length=40,
        widget=forms.TextInput(attrs={"class": FIELD, "placeholder": "e.g. 412345678901"}),
    )

    def clean_reference(self):
        ref = self.cleaned_data["reference"].strip()
        if not re.fullmatch(r"[A-Za-z0-9]{8,40}", ref):
            raise forms.ValidationError("Use only letters and numbers (no spaces).")
        return ref
