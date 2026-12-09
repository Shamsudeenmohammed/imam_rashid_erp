"""Seed software development services and computer hardware products.

The public store is no longer print-only: it also sells systems/software
development services and laptops & computer accessories.  The catalogue stays
the single source of truth (``catalog.Product``), so the storefront picks these
up automatically through the normal selectors.

The seed only creates rows when they do not exist yet, mirroring the behaviour
of the storefront profile seed.  Images are intentionally left blank here  
staff upload product photos through the ERP catalog admin.
"""

from django.db import migrations
from django.utils.text import slugify


SERVICES = [
    {
        "code": "SW-001",
        "name": "Custom Business Web App",
        "kind": "SERVICE",
        "unit": "project",
        "selling_price": "0.00",
        "badge": "Bestseller",
        "is_featured": True,
        "description": (
            "A tailored web application for your business   booking, CRM, "
            "orders or customer portal   designed with you and built by our team."
        ),
        "notes": "Quote-only service. Scope the product to a fixed-price build or a monthly support retainer.",
    },
    {
        "code": "SW-002",
        "name": "Custom Mobile App",
        "kind": "SERVICE",
        "unit": "project",
        "selling_price": "0.00",
        "badge": "New",
        "is_featured": False,
        "description": (
            "A mobile application for iOS and Android that puts your services, "
            "inventory or customers in your customers' pockets."
        ),
        "notes": "Quote-only service. We plan the MVP, prototype and iterate on your feedback.",
    },
]

HARDWARE = [
    {
        "code": "LAP-001",
        "name": 'Laptop   Developer Ultrabook 14',
        "kind": "FINISHED",
        "unit": "pcs",
        "selling_price": "1299.00",
        "cost_price": "980.00",
        "badge": "New",
        "is_featured": True,
        "description": (
            "A 14-inch developer laptop with a fast SSD, 16GB RAM and a crisp "
            "screen   ready for your stack, your designs and your demos."
        ),
    },
    {
        "code": "LAP-002",
        "name": 'Laptop   Executive Ultrabook 13',
        "kind": "FINISHED",
        "unit": "pcs",
        "selling_price": "999.00",
        "cost_price": "760.00",
        "badge": "",
        "is_featured": False,
        "description": (
            "A slim 13-inch executive laptop with all-day battery, enough "
            "power for business apps and quiet enough for focused work."
        ),
    },
]

ACCESSORIES = [
    {
        "code": "ACC-001",
        "name": "Wireless Mouse",
        "kind": "ITEM",
        "unit": "pcs",
        "selling_price": "35.00",
        "cost_price": "18.00",
        "badge": "",
        "is_featured": False,
        "description": "Ergonomic 2.4GHz wireless mouse for daily office and studio work.",
    },
    {
        "code": "ACC-002",
        "name": "Mechanical Keyboard",
        "kind": "ITEM",
        "unit": "pcs",
        "selling_price": "89.00",
        "cost_price": "55.00",
        "badge": "Bestseller",
        "is_featured": False,
        "description": "Hot-swappable mechanical keyboard with tactile switches and USB-C cable.",
    },
]


def _category(apps, organization, name):
    Category = apps.get_model("catalog", "Category")
    category = Category.objects.filter(organization=organization, name=name).first()
    if category is None:
        category = Category.objects.create(organization=organization, name=name)
    return category


def _product(apps, organization, category, defaults):
    Product = apps.get_model("catalog", "Product")
    product = Product.objects.filter(organization=organization, code=defaults["code"]).first()
    slug = slugify(defaults["name"]) or f"product-{defaults['code']}"
    if product is None:
        return Product.objects.create(
            organization=organization,
            category=category,
            kind=defaults["kind"],
            name=defaults["name"],
            slug=slug,
            code=defaults["code"],
            description=defaults.get("description", ""),
            unit=defaults.get("unit", "pcs"),
            cost_price=defaults.get("cost_price", "0.00"),
            selling_price=defaults.get("selling_price", "0.00"),
            badge=defaults.get("badge", ""),
            is_featured=defaults.get("is_featured", False),
            show_in_store=True,
            is_active=True,
            notes=defaults.get("notes", ""),
        )
    # Keep previously seeded rows aligned with the seed data.
    product.slug = slug
    product.name = defaults["name"]
    product.kind = defaults["kind"]
    product.description = defaults.get("description", "")
    product.unit = defaults.get("unit", "pcs")
    product.selling_price = defaults.get("selling_price", "0.00")
    product.save()
    return product


def seed_software_and_hardware(apps, schema_editor):
    Organization = apps.get_model("organizations", "Organization")
    Category = apps.get_model("catalog", "Category")
    Product = apps.get_model("catalog", "Product")

    organization = Organization.objects.filter(is_active=True).order_by("pk").first()
    if organization is None:
        return

    software_category = _category(apps, organization, "Software Development")
    laptops_category = _category(apps, organization, "Laptops & Computers")
    accessories_category = _category(apps, organization, "Computer Accessories")

    for defaults in SERVICES:
        _product(apps, organization, software_category, defaults)
    for defaults in HARDWARE:
        category = laptops_category if defaults["code"].startswith("LAP-") else accessories_category
        _product(apps, organization, category, defaults)
    for defaults in ACCESSORIES:
        _product(apps, organization, accessories_category, defaults)


def unseed_software_and_hardware(apps, schema_editor):
    Organization = apps.get_model("organizations", "Organization")
    Product = apps.get_model("catalog", "Product")

    organization = Organization.objects.filter(is_active=True).order_by("pk").first()
    if organization is None:
        return
    Product.objects.filter(
        organization=organization,
        code__in=[item["code"] for item in SERVICES + HARDWARE + ACCESSORIES],
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("storefront", "0002_seed_store_profile"),
        ("catalog", "0002_productimage_category_image_product_badge_and_more"),
        ("organizations", "0002_branchaccess_uniq_user_primary_branch_and_more"),
    ]

    operations = [
        migrations.RunPython(seed_software_and_hardware, migrations.RunPython.noop),
    ]
