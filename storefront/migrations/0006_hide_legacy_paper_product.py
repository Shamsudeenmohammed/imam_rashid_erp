from django.db import migrations


def hide_legacy_paper_products(apps, schema_editor):
    """Keep the old paper stock out of the digital & IT storefront.

    The company still prints T-shirts and branded items, but general paper
    stock belongs to the old print-shop catalogue. Products remain in the ERP
    for existing stock and orders; they are only hidden from the online shop.
    """
    Product = apps.get_model("catalog", "Product")
    Product.objects.filter(
        category__name="Papers", name="A4 Sheet"
    ).update(show_in_store=False)


def restore_legacy_paper_products(apps, schema_editor):
    Product = apps.get_model("catalog", "Product")
    Product.objects.filter(
        category__name="Papers", name="A4 Sheet"
    ).update(show_in_store=True)


class Migration(migrations.Migration):

    dependencies = [
        ("catalog", "0003_populate_product_slugs"),
        ("storefront", "0005_progress_status_wording"),
    ]

    operations = [
        migrations.RunPython(
            hide_legacy_paper_products,
            restore_legacy_paper_products,
        ),
    ]
