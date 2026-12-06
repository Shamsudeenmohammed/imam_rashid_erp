"""Session-backed shopping cart.

The cart stores only ``{product_id: quantity}``. Prices, names and images are
always read live from the catalogue so a price change is reflected before the
customer pays. Quantities are whole numbers for a friendly storefront UX.
"""

from dataclasses import dataclass
from decimal import Decimal

from django.core.exceptions import ValidationError

from catalog.models import Product

__all__ = ["Cart", "CartLine"]

MAX_QUANTITY = 99


@dataclass
class CartLine:
    product: Product
    quantity: int

    @property
    def unit_price(self):
        return self.product.selling_price

    @property
    def line_total(self):
        return self.unit_price * self.quantity


class Cart:
    SESSION_KEY = "storefront_cart"

    def __init__(self, request):
        self.request = request
        self.session = request.session
        raw = self.session.get(self.SESSION_KEY, {})
        self._items = {}
        if isinstance(raw, dict):
            for key, value in raw.items():
                try:
                    quantity = int(value)
                    product_id = int(key)
                except (TypeError, ValueError):
                    continue
                if quantity > 0 and product_id > 0:
                    self._items[str(product_id)] = min(quantity, MAX_QUANTITY)
        self._lines = None

    # -- persistence -----------------------------------------------------
    def _save(self):
        self.session[self.SESSION_KEY] = self._items
        self.session.modified = True
        self._lines = None

    # -- mutations -------------------------------------------------------
    def add(self, product, quantity=1):
        if not product.is_active or not product.show_in_store:
            raise ValidationError("This product is not available right now.")
        if product.selling_price is None or product.selling_price <= 0:
            raise ValidationError(
                "This product is quote-only. Please contact us for a price."
            )
        try:
            quantity = int(quantity)
        except (TypeError, ValueError):
            quantity = 1
        quantity = max(1, min(quantity, MAX_QUANTITY))
        key = str(product.pk)
        self._items[key] = min(
            self._items.get(key, 0) + quantity, MAX_QUANTITY
        )
        self._save()
        return self._items[key]

    def set_quantity(self, product_id, quantity):
        key = str(product_id)
        if key not in self._items:
            return
        try:
            quantity = int(quantity)
        except (TypeError, ValueError):
            quantity = 1
        if quantity <= 0:
            self._items.pop(key, None)
        else:
            self._items[key] = min(quantity, MAX_QUANTITY)
        self._save()

    def remove(self, product_id):
        self._items.pop(str(product_id), None)
        self._save()

    def clear(self):
        self._items = {}
        self._save()

    # -- reads -----------------------------------------------------------
    @property
    def lines(self):
        if self._lines is None:
            self._lines = self._load_lines()
        return self._lines

    def _load_lines(self):
        if not self._items:
            return []
        ids = [int(key) for key in self._items]
        products = {
            product.pk: product
            for product in Product.objects.filter(
                pk__in=ids, is_active=True, show_in_store=True
            )
            .select_related("category")
            .prefetch_related("gallery")
        }
        lines = []
        changed = False
        for key, quantity in list(self._items.items()):
            product = products.get(int(key))
            if product is None or not product.selling_price or product.selling_price <= 0:
                self._items.pop(key, None)
                changed = True
                continue
            lines.append(CartLine(product=product, quantity=quantity))
        if changed:
            self._save()
        return lines

    @property
    def subtotal(self):
        return sum((line.line_total for line in self.lines), Decimal("0"))

    @property
    def total_quantity(self):
        return sum(self._items.values())

    @property
    def unique_count(self):
        return len(self._items)

    @property
    def is_empty(self):
        return not self._items

    def quantity_of(self, product_id):
        return self._items.get(str(product_id), 0)

    def product_ids(self):
        return [int(key) for key in self._items]
