"""Refresh storefront content for a digital and IT services company.

Printing stays part of the offer (custom T-shirts and branded items), but the
public pages now lead with software development, CCTV installation and IT
gadget sales.  Existing rows are only rewritten when they still contain the
original print-only seed copy, so any content an administrator has already
customised is left alone.
"""

import re

from django.db import migrations, models
from django.utils.text import slugify

OLD_DEFAULTS = {
    "tagline": "Printing, branding & packaging",
    "announcement": "Nationwide delivery available · Secure payment with Paystack",
    "hero_eyebrow": "Accra's print & brand studio",
    "hero_title": "Big ideas, beautifully printed.",
    "hero_subtitle": (
        "From everyday print to show-stopping brand experiences   we turn "
        "your ideas into things people can hold, share and remember."
    ),
    "about_title": "We make print feel personal.",
    "about_lead": (
        "We are a full-service print studio helping businesses show up "
        "beautifully   online and in the real world."
    ),
    "about_body": (
        "What started as a small print shop has grown into a team of "
        "designers, press operators and finishing specialists who care "
        "about the details.\n\n"
        "We combine modern equipment with a hands-on approach: you talk to "
        "the people doing the work, and we keep you updated from first "
        "proof to final delivery. Whether you need fifty business cards or "
        "a full brand rollout, every job gets the same care."
    ),
    "mission": (
        "To make great print accessible to every business   with honest "
        "pricing, thoughtful design and reliable delivery."
    ),
    "vision": (
        "To be the print partner growing brands in Ghana trust first, "
        "because our work speaks before we do."
    ),
}

NEW_DEFAULTS = {
    "tagline": "Software, security, print & IT",
    "announcement": "Software, CCTV, custom printing & IT gadgets · Nationwide delivery",
    "hero_eyebrow": "Digital & IT services in Accra",
    "hero_title": "Technology that works for your business.",
    "hero_subtitle": (
        "We build software, install CCTV systems, print custom T-shirts and "
        "supply reliable laptops and IT accessories — all from one team you "
        "can call."
    ),
    "about_title": "We make technology practical.",
    "about_lead": (
        "We are a digital and IT services company helping businesses run "
        "better, stay secure and look professional — online and on the ground."
    ),
    "about_body": (
        "We started with a simple belief: technology should solve real "
        "problems, not create new ones. Today our team develops software, "
        "installs and maintains CCTV systems, prints custom apparel and "
        "supplies the laptops and accessories businesses rely on every day.\n\n"
        "You deal directly with the people doing the work. We start by "
        "understanding what you need, explain the options in plain language, "
        "and stay available after delivery. Whether it is a new website, a "
        "camera system for your shop, branded T-shirts for your team or a "
        "batch of laptops, every job gets the same care."
    ),
    "mission": (
        "To give businesses one reliable partner for the software, security, "
        "printing and IT equipment they need to grow."
    ),
    "vision": (
        "To be the digital and IT partner businesses in Ghana trust first — "
        "known for practical solutions, honest advice and dependable support."
    ),
}

SERVICES = [
    {
        "code": "CCTV-001",
        "category": "CCTV & Security",
        "name": "CCTV Camera Installation",
        "kind": "SERVICE",
        "unit": "project",
        "selling_price": "0.00",
        "badge": "New",
        "is_featured": True,
        "description": (
            "Professional CCTV installation for homes, shops, offices and "
            "warehouses. We survey the site, recommend the right cameras and "
            "set up secure remote viewing on your phone."
        ),
        "notes": (
            "Quote-only service. Pricing depends on the number of cameras, "
            "site size, cabling and whether remote monitoring is needed."
        ),
    },
    {
        "code": "CCTV-002",
        "category": "CCTV & Security",
        "name": "CCTV Maintenance & Support",
        "kind": "SERVICE",
        "unit": "project",
        "selling_price": "0.00",
        "badge": "",
        "is_featured": False,
        "description": (
            "Health checks, cleaning, troubleshooting and upgrades for the "
            "CCTV system you already have, with support plans for businesses "
            "that need dependable cover."
        ),
        "notes": "Quote-only service. We inspect the existing system before recommending work.",
    },
    {
        "code": "TSH-001",
        "category": "T-Shirt Printing",
        "name": "Custom T-Shirt Printing",
        "kind": "SERVICE",
        "unit": "piece",
        "selling_price": "0.00",
        "badge": "Bestseller",
        "is_featured": True,
        "description": (
            "Custom T-shirts for teams, events, churches and businesses. We "
            "help with artwork, print method and sizing, then handle the bulk "
            "order from proof to delivery."
        ),
        "notes": (
            "Quote-only service. Price per piece depends on quantity, fabric, "
            "print type and number of colours."
        ),
    },
    {
        "code": "TSH-002",
        "category": "T-Shirt Printing",
        "name": "Branded Team Apparel",
        "kind": "SERVICE",
        "unit": "order",
        "selling_price": "0.00",
        "badge": "",
        "is_featured": False,
        "description": (
            "Polos, aprons, caps and event apparel branded with your logo. "
            "Ideal for staff uniforms, launches, church groups and giveaways."
        ),
        "notes": "Quote-only service. We can coordinate sizing, artwork and delivery for the whole team.",
    },
]

GADGETS = [
    {
        "code": "ACC-003",
        "category": "Computer Accessories",
        "name": "24-inch Office Monitor",
        "kind": "FINISHED",
        "unit": "pcs",
        "selling_price": "349.00",
        "cost_price": "260.00",
        "badge": "",
        "is_featured": False,
        "description": (
            "A sharp 24-inch monitor for office work, design and multitasking, "
            "with HDMI and VGA inputs and a height-adjustable stand."
        ),
        "notes": "",
    },
    {
        "code": "ACC-004",
        "category": "Computer Accessories",
        "name": "USB-C 6-in-1 Hub",
        "kind": "ITEM",
        "unit": "pcs",
        "selling_price": "149.00",
        "cost_price": "95.00",
        "badge": "",
        "is_featured": False,
        "description": (
            "Connect a monitor, charger, mouse and more through one USB-C port. "
            "A practical addition for laptops and hybrid teams."
        ),
        "notes": "",
    },
]


OLD_MARKERS = {
    "tagline": ("printing, branding & packaging",),
    "announcement": ("secure payment with paystack",),
    "hero_eyebrow": ("print & brand studio",),
    "hero_title": ("beautifully printed",),
    "hero_subtitle": ("everyday print", "show-stopping brand experiences"),
    "about_title": ("make print feel personal",),
    "about_lead": ("full-service print studio",),
    "about_body": ("print shop", "press operators"),
    "mission": ("make great print accessible",),
    "vision": ("print partner",),
}


def _normalise(value):
    value = str(value or "").replace("—", "-").replace("–", "-")
    return re.sub(r"\s+", " ", value).strip()


def _is_old_default(value, field):
    if not value:
        return True
    if _normalise(value) == _normalise(OLD_DEFAULTS[field]):
        return True
    lowered = value.lower()
    return any(marker in lowered for marker in OLD_MARKERS.get(field, ()))


def refresh_store_profile(apps, schema_editor):
    StoreProfile = apps.get_model("storefront", "StoreProfile")
    for profile in StoreProfile.objects.all():
        changed = []
        for field, new_value in NEW_DEFAULTS.items():
            if _is_old_default(getattr(profile, field), field):
                setattr(profile, field, new_value)
                changed.append(field)
        if changed:
            profile.save(update_fields=changed)


def refresh_catalogue(apps, schema_editor):
    Organization = apps.get_model("organizations", "Organization")
    Category = apps.get_model("catalog", "Category")
    Product = apps.get_model("catalog", "Product")

    organization = Organization.objects.filter(is_active=True).order_by("pk").first()
    if organization is None:
        return

    category_names = {"CCTV & Security", "T-Shirt Printing", "Computer Accessories"}
    categories = {}
    for name in category_names:
        category, _ = Category.objects.get_or_create(
            organization=organization, name=name
        )
        categories[name] = category

    for defaults in SERVICES + GADGETS:
        if Product.objects.filter(
            organization=organization, code=defaults["code"]
        ).exists():
            continue
        Product.objects.create(
            organization=organization,
            category=categories[defaults["category"]],
            kind=defaults["kind"],
            name=defaults["name"],
            slug=slugify(defaults["name"]),
            code=defaults["code"],
            description=defaults["description"],
            unit=defaults["unit"],
            cost_price=defaults.get("cost_price", "0.00"),
            selling_price=defaults["selling_price"],
            badge=defaults["badge"],
            is_featured=defaults["is_featured"],
            show_in_store=True,
            is_active=True,
            notes=defaults.get("notes", ""),
        )


def clear_storefront_refresh(apps, schema_editor):
    """Leave catalogue data in place when reversing; content reverts via fields."""


class Migration(migrations.Migration):

    dependencies = [
        ('storefront', '0003_seed_software_hardware_products'),
    ]

    operations = [
        migrations.AlterField(
            model_name='onlineorder',
            name='delivery_method',
            field=models.CharField(choices=[('PICKUP', 'Pick up from our office'), ('DELIVERY', 'Deliver to my address')], default='DELIVERY', max_length=10),
        ),
        migrations.AlterField(
            model_name='storeprofile',
            name='about_body',
            field=models.TextField(blank=True, default='We started with a simple belief: technology should solve real problems, not create new ones. Today our team develops software, installs and maintains CCTV systems, prints custom apparel and supplies the laptops and accessories businesses rely on every day.\n\nYou deal directly with the people doing the work. We start by understanding what you need, explain the options in plain language, and stay available after delivery. Whether it is a new website, a camera system for your shop, branded T-shirts for your team or a batch of laptops, every job gets the same care.'),
        ),
        migrations.AlterField(
            model_name='storeprofile',
            name='about_lead',
            field=models.TextField(blank=True, default='We are a digital and IT services company helping businesses run better, stay secure and look professional — online and on the ground.'),
        ),
        migrations.AlterField(
            model_name='storeprofile',
            name='about_title',
            field=models.CharField(blank=True, default='We make technology practical.', max_length=200),
        ),
        migrations.AlterField(
            model_name='storeprofile',
            name='announcement',
            field=models.CharField(blank=True, default='Software, CCTV, custom printing & IT gadgets · Nationwide delivery', max_length=200),
        ),
        migrations.AlterField(
            model_name='storeprofile',
            name='hero_eyebrow',
            field=models.CharField(blank=True, default='Digital & IT services in Accra', max_length=120),
        ),
        migrations.AlterField(
            model_name='storeprofile',
            name='hero_image',
            field=models.ImageField(blank=True, help_text='Optional hero image. Leave blank for the built-in technology collage.', upload_to='storefront/hero/'),
        ),
        migrations.AlterField(
            model_name='storeprofile',
            name='hero_subtitle',
            field=models.TextField(blank=True, default='We build software, install CCTV systems, print custom T-shirts and supply reliable laptops and IT accessories — all from one team you can call.'),
        ),
        migrations.AlterField(
            model_name='storeprofile',
            name='hero_title',
            field=models.CharField(blank=True, default='Technology that works for your business.', max_length=200),
        ),
        migrations.AlterField(
            model_name='storeprofile',
            name='mission',
            field=models.TextField(blank=True, default='To give businesses one reliable partner for the software, security, printing and IT equipment they need to grow.'),
        ),
        migrations.AlterField(
            model_name='storeprofile',
            name='tagline',
            field=models.CharField(blank=True, default='Software, security, print & IT', max_length=120),
        ),
        migrations.AlterField(
            model_name='storeprofile',
            name='vision',
            field=models.TextField(blank=True, default='To be the digital and IT partner businesses in Ghana trust first — known for practical solutions, honest advice and dependable support.'),
        ),
        migrations.RunPython(refresh_store_profile, migrations.RunPython.noop),
        migrations.RunPython(refresh_catalogue, clear_storefront_refresh),
    ]
