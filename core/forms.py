from django import forms

__all__ = ["BootstrapFormMixin", "BranchScopedFormMixin"]


class BootstrapFormMixin:
    """Adds Bootstrap classes to widgets at form initialization."""

    def apply_bootstrap_classes(self):
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault("class", "form-check-input")
            elif isinstance(widget, forms.Select):
                widget.attrs.setdefault("class", "form-select")
            elif isinstance(widget, (forms.TextInput, forms.EmailInput, forms.PasswordInput,
                                     forms.Textarea, forms.NumberInput, forms.URLInput,
                                     forms.DateInput, forms.DateTimeInput, forms.FileInput)):
                widget.attrs.setdefault("class", "form-control")
            else:
                widget.attrs.setdefault("class", "form-control")


class BranchScopedFormMixin(BootstrapFormMixin):
    """Scope model-choice fields to the branches the acting user operates in.

    Forms using this mixin must be instantiated with a ``request`` kwarg.
    """

    branch_fields = ("branch",)
    other_scoped = ()

    def __init__(self, *args, **kwargs):
        self.request = kwargs.pop("request", None) or getattr(self, "request", None)
        super().__init__(*args, **kwargs)
        self.apply_bootstrap_classes()
        if self.request and self.request.user.is_authenticated:
            from organizations.access import user_branches

            branches = user_branches(self.request.user)
            for name in self.branch_fields:
                if name in self.fields:
                    self.fields[name].queryset = branches
            for name, qs in self.other_scoped:
                if name in self.fields:
                    self.fields[name].queryset = qs(branches) if callable(qs) else qs
