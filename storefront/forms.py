"""Public-facing forms."""

import re
import uuid

from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.contrib.auth.password_validation import validate_password

from accounts.models import User

from .models import DELIVERY_METHODS

__all__ = [
    "CheckoutForm",
    "ContactForm",
    "NewsletterForm",
    "TrackOrderForm",
    "CustomerSignupForm",
    "CustomerLoginForm",
    "CustomerProfileForm",
    "CustomerPasswordChangeForm",
    "ClaimOrderForm",
]

CONTACT_SUBJECT_SUGGESTIONS = [
    "Software development project",
    "CCTV installation or support",
    "T-shirt printing / branded items",
    "Laptop, gadget or accessory enquiry",
    "Website or IT support",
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
            attrs={"autocomplete": "address-level2", "placeholder": "e.g. Northern"}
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
                "placeholder": "e.g. Custom software project, CCTV installation, 50 T-shirts, laptop enquiry",
                "list": "contact-subject-suggestions",
            }
        ),
        help_text="Tell us what you need: software, CCTV, printing, IT gadgets or a mix.",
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


# ---------------------------------------------------------------------------
# Customer accounts
# ---------------------------------------------------------------------------


def _check_phone(phone):
    phone = (phone or "").strip()
    if not phone:
        return phone
    digits = re.sub(r"\D", "", phone)
    if len(digits) < 7:
        raise forms.ValidationError("Enter a valid phone number.")
    return phone


def _split_name(name):
    """Split a single 'Full name' field into first / last for the user model."""
    cleaned = re.sub(r"\s+", " ", (name or "").strip())
    if not cleaned:
        return "", ""
    first, _, last = cleaned.partition(" ")
    return first, last


def _unique_customer_username():
    """A generated username; customers log in with email, not username."""
    while True:
        candidate = f"customer-{uuid.uuid4().hex}"
        if not User.objects.filter(username__iexact=candidate).exists():
            return candidate


class CustomerSignupForm(forms.Form):
    full_name = forms.CharField(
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
    password1 = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(
            attrs={"autocomplete": "new-password"}, render_value=False
        ),
        help_text="At least 8 characters. Avoid passwords that are easy to guess.",
    )
    password2 = forms.CharField(
        label="Confirm password",
        widget=forms.PasswordInput(
            attrs={"autocomplete": "new-password"}, render_value=False
        ),
    )
    marketing_opt_in = forms.BooleanField(
        label="Send me occasional useful updates about products and services.",
        required=False,
    )
    website = forms.CharField(required=False, widget=forms.HiddenInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _add_classes(self.fields)

    def clean_full_name(self):
        name = re.sub(r"\s+", " ", (self.cleaned_data.get("full_name") or "").strip())
        if len(name) < 2:
            raise forms.ValidationError("Enter your name.")
        return name

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "An account with this email address already exists. "
                "Sign in instead, or use a different email."
            )
        if User.objects.filter(username__iexact=email).exists():
            raise forms.ValidationError(
                "An account with this email address already exists. Sign in instead."
            )
        return email

    def clean_phone(self):
        phone = _check_phone(self.cleaned_data.get("phone"))
        if not phone:
            raise forms.ValidationError("Enter a phone number.")
        return phone

    def clean_website(self):
        # Honeypot: a real customer never fills this hidden field.
        if self.cleaned_data.get("website"):
            raise forms.ValidationError("Spam detected.")
        return ""

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("password1")
        password2 = cleaned.get("password2")
        if password1 and password2 and password1 != password2:
            self.add_error("password2", "Passwords do not match.")
        if password1:
            email = cleaned.get("email") or ""
            first_name, last_name = _split_name(cleaned.get("full_name") or "")
            probe_user = User(
                username=_unique_customer_username(),
                email=email,
                first_name=first_name,
                last_name=last_name,
            )
            try:
                validate_password(password1, user=probe_user)
            except forms.ValidationError as exc:
                self.add_error("password1", exc)
        return cleaned

    def save(self):
        """Create the customer account. The caller logs them in."""
        first_name, last_name = _split_name(self.cleaned_data["full_name"])
        email = self.cleaned_data["email"]
        user = User(
            username=_unique_customer_username(),
            email=email,
            first_name=first_name,
            last_name=last_name,
            phone=self.cleaned_data["phone"],
            account_type=User.AccountType.CUSTOMER,
            marketing_opt_in=bool(self.cleaned_data.get("marketing_opt_in")),
            is_active=True,
            is_staff=False,
            is_superuser=False,
        )
        user.set_password(self.cleaned_data["password1"])
        user.save()
        return user


class CustomerLoginForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Email address"
        self.fields["username"].widget.attrs.setdefault("autocomplete", "email")
        self.fields["username"].widget.attrs.setdefault("placeholder", "you@example.com")
        self.fields["password"].widget.attrs.setdefault("autocomplete", "current-password")
        _add_classes(self.fields)

    def clean_username(self):
        return (self.cleaned_data.get("username") or "").strip()


class CustomerProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = [
            "first_name",
            "last_name",
            "phone",
            "default_address",
            "default_city",
            "marketing_opt_in",
        ]
        labels = {
            "first_name": "First name",
            "last_name": "Last name",
            "phone": "Phone number",
            "default_address": "Default delivery address",
            "default_city": "City / town",
            "marketing_opt_in": "Send me occasional useful updates.",
        }
        widgets = {
            "first_name": forms.TextInput(attrs={"autocomplete": "given-name"}),
            "last_name": forms.TextInput(attrs={"autocomplete": "family-name"}),
            "phone": forms.TextInput(attrs={"autocomplete": "tel"}),
            "default_address": forms.Textarea(
                attrs={"rows": 2, "autocomplete": "street-address"}
            ),
            "default_city": forms.TextInput(attrs={"autocomplete": "address-level2"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["first_name"].required = True
        self.fields["last_name"].required = False
        self.fields["phone"].required = False
        self.fields["default_address"].required = False
        self.fields["default_city"].required = False
        _add_classes(self.fields)

    def clean_first_name(self):
        name = (self.cleaned_data.get("first_name") or "").strip()
        if not name:
            raise forms.ValidationError("Enter your first name.")
        return name

    def clean_last_name(self):
        return (self.cleaned_data.get("last_name") or "").strip()

    def clean_phone(self):
        return _check_phone(self.cleaned_data.get("phone"))

    def clean_default_address(self):
        return (self.cleaned_data.get("default_address") or "").strip()

    def clean_default_city(self):
        return (self.cleaned_data.get("default_city") or "").strip()


class CustomerPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["old_password"].label = "Current password"
        self.fields["new_password1"].label = "New password"
        self.fields["new_password2"].label = "Confirm new password"
        self.fields["old_password"].widget.attrs["autocomplete"] = "current-password"
        self.fields["new_password1"].widget.attrs["autocomplete"] = "new-password"
        self.fields["new_password2"].widget.attrs["autocomplete"] = "new-password"
        _add_classes(self.fields)


class ClaimOrderForm(forms.Form):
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
