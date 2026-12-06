"""Create a storefront profile for every active organization.

The storefront works without a saved profile (it falls back to defaults), but
seeding one means staff can immediately edit the content in the admin instead
of seeing an empty "add" form.
"""

from django.db import migrations


def seed_profiles(apps, schema_editor):
    Organization = apps.get_model("organizations", "Organization")
    Branch = apps.get_model("organizations", "Branch")
    StoreProfile = apps.get_model("storefront", "StoreProfile")

    for organization in Organization.objects.filter(is_active=True).order_by("pk"):
        if StoreProfile.objects.filter(organization=organization).exists():
            continue
        branch = (
            Branch.objects.filter(organization=organization, is_active=True)
            .order_by("pk")
            .first()
        )
        StoreProfile.objects.create(organization=organization, branch=branch)


class Migration(migrations.Migration):

    dependencies = [
        ("storefront", "0001_initial"),
        ("organizations", "0002_branchaccess_uniq_user_primary_branch_and_more"),
    ]

    operations = [
        migrations.RunPython(seed_profiles, migrations.RunPython.noop),
    ]
