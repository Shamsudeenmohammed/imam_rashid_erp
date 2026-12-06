"""Read helpers shared by storefront views and the context processor."""

from django.db.models import Count, Q

from catalog.models import Category, Product

__all__ = ["published_products", "storefront_categories", "featured_products"]


def published_products(profile=None):
    """Products visible on the public storefront."""
    queryset = Product.objects.filter(is_active=True, show_in_store=True)
    if profile is not None and profile.organization_id:
        queryset = queryset.filter(organization_id=profile.organization_id)
    return queryset.select_related("category").prefetch_related("gallery")


def storefront_categories(profile=None):
    """Categories that currently contain at least one published product."""
    queryset = Category.objects.filter(is_active=True)
    if profile is not None and profile.organization_id:
        queryset = queryset.filter(organization_id=profile.organization_id)
    return (
        queryset.annotate(
            store_product_count=Count(
                "products",
                filter=Q(products__is_active=True, products__show_in_store=True),
            )
        )
        .filter(store_product_count__gt=0)
        .order_by("name")
    )


def featured_products(profile=None, limit=8):
    """Featured products, falling back to the newest published products."""
    queryset = published_products(profile)
    featured = list(queryset.filter(is_featured=True)[:limit])
    if featured:
        return featured
    return list(queryset.order_by("-created_at", "name")[:limit])
