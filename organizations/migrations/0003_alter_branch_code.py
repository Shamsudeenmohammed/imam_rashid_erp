from django.db import migrations, models


def rename_accra_branch(apps, schema_editor):
    Branch = apps.get_model("organizations", "Branch")

    old_branch = Branch.objects.filter(code="ACC-01").first()
    if old_branch is None:
        return

    if old_branch.name == "Accra Branch":
        old_branch.name = "Northern Branch"
    if old_branch.address:
        old_branch.address = old_branch.address.replace("Accra", "Northern")

    if not Branch.objects.filter(code="NOR-01").exclude(pk=old_branch.pk).exists():
        old_branch.code = "NOR-01"

    old_branch.save(update_fields=["name", "address", "code", "updated_at"])


class Migration(migrations.Migration):

    dependencies = [
        ("organizations", "0002_branchaccess_uniq_user_primary_branch_and_more"),
    ]

    operations = [
        migrations.RunPython(
            rename_accra_branch,
            reverse_code=migrations.RunPython.noop,
        ),
        migrations.AlterField(
            model_name="branch",
            name="code",
            field=models.CharField(
                help_text="Short unique code, e.g. NOR-01.",
                max_length=20,
            ),
        ),
    ]
