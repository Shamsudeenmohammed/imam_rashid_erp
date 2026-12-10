import re

from django.db import migrations, models


COPY_FIELDS = [
    "brand_name",
    "tagline",
    "announcement",
    "hero_eyebrow",
    "hero_title",
    "hero_subtitle",
    "about_title",
    "about_lead",
    "about_body",
    "mission",
    "vision",
    "address",
]


def _northern_copy(text):
    """Replace standalone Accra references, leaving unrelated text intact."""
    text = re.sub(r"\bAccra\b", "Northern", text)
    text = re.sub(r"\bACCRA\b", "NORTHERN", text)
    text = re.sub(r"\baccra\b", "northern", text)
    return text


def replace_accra_with_northern(apps, schema_editor):
    StoreProfile = apps.get_model("storefront", "StoreProfile")
    for profile in StoreProfile.objects.all():
        changed_fields = []
        for field in COPY_FIELDS:
            value = getattr(profile, field, "") or ""
            updated = _northern_copy(value)
            if updated != value:
                setattr(profile, field, updated)
                changed_fields.append(field)
        if changed_fields:
            profile.save(update_fields=changed_fields + ["updated_at"])


class Migration(migrations.Migration):

    dependencies = [
        ("storefront", "0007_onlineorder_customer_and_more"),
    ]

    operations = [
        migrations.AlterField(
            model_name="storeprofile",
            name="hero_eyebrow",
            field=models.CharField(
                blank=True,
                default="Digital & IT services in Northern",
                max_length=120,
            ),
        ),
        migrations.RunPython(
            replace_accra_with_northern,
            reverse_code=migrations.RunPython.noop,
        ),
    ]
