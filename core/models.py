from django.db import models
from django.db.models.deletion import ProtectedError

__all__ = ["BaseModel", "ActiveModel", "ProtectedDeleteMixin"]


class BaseModel(models.Model):
    """Abstract base that adds created/updated timestamps to every model."""

    created_at = models.DateTimeField(auto_now_add=True, editable=False)
    updated_at = models.DateTimeField(auto_now=True, editable=False)

    class Meta:
        abstract = True


class ActiveModel(models.Model):
    """Abstract base for entities that can be soft-disabled instead of deleted."""

    is_active = models.BooleanField(
        default=True,
        help_text="Deactivating the record keeps history intact while preventing new use.",
    )

    class Meta:
        abstract = True


class ProtectedDeleteMixin(models.Model):
    """Abstract base that forbids hard deletion.

    Important reference and transactional records are never deleted   they are
    deactivated (``is_active = False``) so that historical links and audit
    entries stay resolvable. This guard raises ``ProtectedError`` for both the
    Django admin and programmatic ``instance.delete()`` calls.
    """

    delete_guard_message = (
        "This record is protected and must not be deleted. Deactivate it instead."
    )

    class Meta:
        abstract = True

    def delete(self, *args, **kwargs):
        raise ProtectedError(self.delete_guard_message, [self])