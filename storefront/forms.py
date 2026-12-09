"""Public-facing forms."""

import re

from django import forms

from .models import DELIVERY_METHODS

__all__ = [
    "CheckoutForm",
    "ContactForm",
    "NewsletterForm",
    "TrackOrderForm",
]

CONTACT_SUBJECT_SUGGESTIONS = [
    "Custom print project",
    "Custom software project",
    "Business software / system",
    "Laptop & computer enquiry",
    "General question",
]


def _add_classes(fields):
    for field in fields.values():
        widget = field.widget
        if isinstance(widget, (forms.RadioSelect, forms.HiddenInput)):
            continue
        if isinstance(widget, forms.CheckboxInput):
            widget.attrs.setdefault("class", "form-check-input")
        elif isinstance(widget, forms.Select):
            widget.attrs.setdefault("class", "store-select")
        else:
            widget.attrs.setdefault("class", "store-input")


class CheckoutForm(forms.Form):
    customer_name = forms.CharField(
        label="Full name",
        max_length=200,
        widget=forms.TextInput(
            attrs={"autocomplete": "name", "placeholder": "e.g. Ama Mensah"}
        ),
    )
    email = forms.EmailField(
        label="Email address",
        widget=forms.EmailInput(
            attrs={"autocomplete": "email", "placeholder": "you@example.com"}
        ),
    )
    phone = forms.CharField(
        label="Phone number",
        max_length=30,
        widget=forms.TextInput(
            attrs={"autocomplete": "tel", "placeholder": "e.g. 024 000 0000"}
        ),
    )
    delivery_method = forms.ChoiceField(
        label="How would you like to receive your order?",
        choices=DELIVERY_METHODS,
        initial="DELIVERY",
        widget=forms.RadioSelect,
    )
    address = forms.CharField(
        label="Delivery address",
        required=False,
        widget=forms.Textarea(
            attrs={
                "rows": 2,
                "autocomplete": "street-address",
                "placeholder": "House number, street, area…",
            }
        ),
    )
    city = forms.CharField(
        label="City / town",
        required=False,
        max_length=100,
        widget=forms.TextInput(
            attrs={"autocomplete": "address-level2", "placeholder": "e.g. Accra"}
        ),
    )
    notes = forms.CharField(
        label="Order notes (optional)",
        required=False,
        widget=forms.Textarea(
            attrs={
                "rows": 3,
                "placeholder": "Anything we should know about your order?",
            }
        ),
    )
    website = forms.CharField(required=False, widget=forms.HiddenInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _add_classes(self.fields)

    def clean_website(self):
        # Honeypot: a real customer never fills this hidden field.
        if self.cleaned_data.get("website"):
            raise forms.ValidationError("Spam detected.")
        return ""

    def clean_phone(self):
        phone = (self.cleaned_data.get("phone") or "").strip()
        digits = re.sub(r"\D", "", phone)
        if len(digits) < 7:
            raise forms.ValidationError("Enter a valid phone number.")
        return phone

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("delivery_method") == "DELIVERY":
            if not cleaned.get("address"):
                self.add_error(
                    "address", "Please enter the address where we should deliver."
                )
            if not cleaned.get("city"):
                self.add_error("city", "Please enter the city or town.")
        return cleaned


class ContactForm(forms.Form):
    name = forms.CharField(
        label="Your name",
        max_length=150,
        widget=forms.TextInput(attrs={"autocomplete": "name"}),
    )
    email = forms.EmailField(
        label="Email address",
        widget=forms.EmailInput(attrs={"autocomplete": "email"}),
    )
    phone = forms.CharField(
        label="Phone number (optional)",
        max_length=30,
        required=False,
        widget=forms.TextInput(attrs={"autocomplete": "tel"}),
    )
    subject = forms.CharField(
        label="What can we help with?",
        max_length=200,
        widget=forms.TextInput(
            attrs={
                "placeholder": "e.g. Quote for 500 flyers, custom software project, laptop enquiry",
                "list": "contact-subject-suggestions",
            }
        ),
        help_text="Tell us what you need   print, software, hardware or a mix.",
    )
    message = forms.CharField(
        label="Your message",
        min_length=10,
        widget=forms.Textarea(
            attrs={"rows": 6, "placeholder": "Tell us a little about your project…"}
        ),
    )
    website = forms.CharField(required=False, widget=forms.HiddenInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _add_classes(self.fields)

    def clean_website(self):
        if self.cleaned_data.get("website"):
            raise forms.ValidationError("Spam detected.")
        return ""

    def clean_email(self):
        return (self.cleaned_data.get("email") or "").strip().lower()


class NewsletterForm(forms.Form):
    email = forms.EmailField(
        widget=forms.EmailInput(
            attrs={
                "class": "store-input newsletter-input",
                "placeholder": "Your email address",
                "autocomplete": "email",
                "aria-label": "Email address for newsletter",
            }
        )
    )
    website = forms.CharField(required=False, widget=forms.HiddenInput)

    def clean_email(self):
        return (self.cleaned_data.get("email") or "").strip().lower()


class TrackOrderForm(forms.Form):
    reference = forms.CharField(
        label="Order reference",
        max_length=32,
        widget=forms.TextInput(
            attrs={
                "class": "store-input",
                "placeholder": "e.g. WEB-2026-AB3K9XQ2P",
                "autocomplete": "off",
            }
        ),
    )

    def clean_reference(self):
        return (self.cleaned_data.get("reference") or "").strip().upper()
