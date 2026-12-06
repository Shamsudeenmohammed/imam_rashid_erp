"""Template context for the public storefront only.

Keeping this processor scoped to storefront pages avoids extra queries on every
ERP/admin request.
"""

from .cart import Cart
from .models import StoreProfile
from .paystack import demo_mode, is_configured
from .selectors import storefront_categories

__all__ = ["storefront_context"]


def storefront_context(request):
    resolver_match = getattr(request, "resolver_match", None)
    if getattr(resolver_match, "app_name", None) != "storefront":
        return {}

    profile = StoreProfile.load()
    cart = Cart(request)
    return {
        "store_profile": profile,
        "store_cart": cart,
        "store_cart_count": cart.total_quantity,
        "store_nav_categories": list(storefront_categories(profile)[:6]),
        "store_currency": profile.display_currency,
        "store_demo_mode": demo_mode(),
        "store_paystack_ready": is_configured(),
    }
