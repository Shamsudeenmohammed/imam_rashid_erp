"""Give every existing product a stable storefront slug.

New products get a slug from ``Product.save()``; this migration backfills rows
that existed before the storefront fields were added so their detail pages work
immediately after deployment.
"""

from django.db import migrations
from django.utils.text import slugify


def populate_slugs(apps, schema_editor):
    Product = apps.get_model("catalog", "Product")
    used = set(
        Product.objects.exclude(slug__isnull=True)
        .exclude(slug="")
        .values_list("slug", flat=True)
    )

    for product in Product.objects.filter(slug__isnull=True).order_by("pk"):
        base = slugify(product.name)[:200] or f"product-{product.pk}"
        slug = base
        suffix = 2
        while slug in used:
            slug = f"{base}-{suffix}"[:220]
            suffix += 1
        product.slug = slug
        product.save(update_fields=["slug"])
        used.add(slug)


class Migration(migrations.Migration):

    dependencies = [
        ("catalog", "0002_productimage_category_image_product_badge_and_more"),
    ]

    operations = [
        migrations.RunPython(populate_slugs, migrations.RunPython.noop),
    ]
