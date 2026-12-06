from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import Permission

from core.forms import BootstrapFormMixin

from .models import Role, User

__all__ = [
    "UserCreateForm",
    "UserUpdateForm",
    "UserPasswordForm",
    "RoleForm",
]

USER_FIELDS = [
    "username",
    "first_name",
    "last_name",
    "email",
    "phone",
    "job_title",
]


class UserCreateForm(BootstrapFormMixin, UserCreationForm):
    phone = forms.CharField(max_length=30, required=False)
    job_title = forms.CharField(max_length=150, required=False)

    class Meta:
        model = User
        fields = USER_FIELDS + ["is_account_owner", "is_active"]

    def __init__(self, *args, **kwargs):
        self.request = kwargs.pop("request", None)
        super().__init__(*args, **kwargs)
        self.apply_bootstrap_classes()
        self._protect_ownership()

    def _protect_ownership(self):
        """Only superusers may create accounts with owner rights."""
        if self.request and self.request.user.is_superuser:
            return
        field = self.fields.get("is_account_owner")
        if field:
            del self.fields["is_account_owner"]


class UserUpdateForm(BootstrapFormMixin, forms.ModelForm):
    phone = forms.CharField(max_length=30, required=False)
    job_title = forms.CharField(max_length=150, required=False)

    class Meta:
        model = User
        fields = USER_FIELDS + ["is_account_owner", "is_active"]

    def __init__(self, *args, **kwargs):
        self.request = kwargs.pop("request", None)
        super().__init__(*args, **kwargs)
        self.apply_bootstrap_classes()
        self._protect_ownership()

    def _protect_ownership(self):
        """Only superusers may grant owner rights or remove them.

        The active owner (if any) can never be demoted through this form, and
        a non-superuser can never promote themselves or a colleague.
        """
        if self.request and self.request.user.is_superuser:
            return
        field = self.fields.get("is_account_owner")
        if field:
            field.disabled = True
            field.help_text = "Owner rights can only be changed by a superuser."

    def clean_is_account_owner(self):
        if not (self.request and self.request.user.is_superuser):
            return bool(self.instance and self.instance.is_account_owner)
        return self.cleaned_data["is_account_owner"]


class UserPasswordForm(BootstrapFormMixin, forms.Form):
    new_password = forms.CharField(
        label="New password",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    confirm_password = forms.CharField(
        label="Confirm new password",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.apply_bootstrap_classes()

    def clean_new_password(self):
        password = self.cleaned_data["new_password"]
        self._validate_password(password)
        return password

    def _validate_password(self, password):
        from django.contrib.auth.password_validation import validate_password

        if self.user is not None:
            validate_password(password, user=self.user)

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get("new_password")
        p2 = cleaned.get("confirm_password")
        if p1 and p2 and p1 != p2:
            self.add_error("confirm_password", "Passwords do not match.")
        return cleaned

    def save(self):
        password = self.cleaned_data["new_password"]
        self.user.set_password(password)
        self.user.save(update_fields=["password", "updated_at"])
        return self.user


class RoleForm(BootstrapFormMixin, forms.ModelForm):
    permissions = forms.ModelMultipleChoiceField(
        queryset=Permission.objects.select_related("content_type").order_by(
            "content_type__app_label", "codename"
        ),
        widget=forms.CheckboxSelectMultiple,
        required=False,
        label="Permissions",
        help_text="Permissions granted to every user assigned this role.",
    )

    class Meta:
        model = Role
        fields = ["name", "code", "is_active", "description", "permissions"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_bootstrap_classes()
        # Only expose ERP app permissions (accounts, organizations, audit and
        # future local modules) — never Django's internal admin/auth noise.
        self.fields["permissions"].queryset = (
            Permission.objects.select_related("content_type")
            .exclude(content_type__app_label__in=["admin", "auth", "contenttypes", "sessions"])
            .order_by("content_type__app_label", "codename")
        )
        instance = kwargs.get("instance")
        if instance and instance.is_system:
            self.fields["code"].disabled = True
            self.fields["code"].help_text = "System role codes cannot be changed."