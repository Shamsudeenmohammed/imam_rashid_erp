"""Shared, small business helpers used across apps.

Nothing here should become an app-specific rule   single-use rules live in the
service module of the owning app.
"""

from django.utils import timezone

__all__ = ["next_document_number"]


def next_document_number(prefix, model, field="created_at", width=4):
    """Human-friendly sequential document number per calendar year.

    e.g. ``SO-2026-0001``. A DB unique constraint on ``(organization, number)``
    is the backstop against collisions.
    """
    year = timezone.localdate().year
    count = (
        model.objects.filter(**{f"{field}__year": year}).count() + 1
    )
    return f"{prefix}-{year}-{count:0{width}d}"