from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.utils.text import slugify

from core.models import ActiveModel, BaseModel

PRODUCT_KIND = [
    ("ITEM", "Inventory item"),
    ("FINISHED", "Finished product"),
    ("SERVICE", "Service"),
]

__all__ = ["Category", "Product", "ProductImage", "PRODUCT_KIND"]


class Category(BaseModel, ActiveModel):
    """Product grouping, e.g. Paper, Ink, Binding, Packaging."""

    class Meta:
        ordering = ("name",)
        verbose_name = "category"
        verbose_name_plural = "categories"
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "name"), name="uniq_org_category_name"
            )
        ]

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="product_categories",
    )
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    image = models.ImageField(
        upload_to="catalog/categories/",
        blank=True,
        help_text="Optional image shown on the online store category cards.",
    )

    def __str__(self):
        return self.name


class Product(BaseModel, ActiveModel):
    """An inventory item, a finished product or a service.

    ``ITEM`` and ``FINISHED`` consume stock; ``SERVICE`` never touches
    inventory. All prices are ``Decimal``.
    """

    class Meta:
        ordering = ("name",)
        verbose_name = "product"
        verbose_name_plural = "products"
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "code"),
                condition=~Q(code=""),
                name="uniq_org_product_code",
            ),
            models.CheckConstraint(
                condition=Q(cost_price__gte=0) & Q(selling_price__gte=0),
                name="product_prices_nonneg",
            ),
            models.CheckConstraint(
                condition=Q(reorder_level__gte=0), name="product_reorder_nonneg"
            ),
            models.CheckConstraint(
                condition=Q(compare_at_price__isnull=True)
                | Q(compare_at_price__gte=0),
                name="product_compare_price_nonneg",
            ),
        ]

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="products",
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="products",
    )
    kind = models.CharField(
        "product type", max_length=12, choices=PRODUCT_KIND, default="ITEM"
    )
    name = models.CharField(max_length=200)
    slug = models.SlugField(
        max_length=220,
        unique=True,
        blank=True,
        null=True,
        help_text="Automatically generated from the product name.",
    )
    code = models.CharField(
        "SKU / code", max_length=50, blank=True,
        help_text="Unique product code within the organization.",
    )
    description = models.TextField(
        blank=True,
        help_text="Customer-facing description shown on the online store.",
    )
    image = models.ImageField(
        upload_to="catalog/products/",
        blank=True,
        help_text="Main image shown on the online store.",
    )
    unit = models.CharField(max_length=20, default="pcs")
    cost_price = models.DecimalField(
        "cost price", max_digits=14, decimal_places=2, default=0
    )
    selling_price = models.DecimalField(
        "selling price", max_digits=14, decimal_places=2, default=0
    )
    compare_at_price = models.DecimalField(
        "compare-at price",
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Optional original price; shows a discount on the storefront.",
    )
    reorder_level = models.DecimalField(
        "reorder level", max_digits=14, decimal_places=3, default=0
    )
    badge = models.CharField(
        max_length=30,
        blank=True,
        help_text="Optional storefront badge, e.g. Bestseller or New.",
    )
    is_featured = models.BooleanField(
        default=False,
        help_text="Feature this product on the home page.",
    )
    show_in_store = models.BooleanField(
        default=True,
        help_text="Publish this product on the online store.",
    )
    notes = models.TextField(blank=True)

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = self._unique_slug()
        super().save(*args, **kwargs)

    def _unique_slug(self):
        base = slugify(self.name)[:200] or f"product-{self.pk or 'new'}"
        slug = base
        suffix = 2
        queryset = type(self).objects.all()
        if self.pk:
            queryset = queryset.exclude(pk=self.pk)
        while queryset.filter(slug=slug).exists():
            slug = f"{base}-{suffix}"[:220]
            suffix += 1
        return slug

    def get_absolute_url(self):
        if self.slug:
            return reverse("storefront:product_detail", args=[self.slug])
        return reverse("storefront:shop")

    @property
    def storefront_image(self):
        if self.image:
            return self.image
        first = self.gallery.first()
        return first.image if first else None

    @property
    def is_on_sale(self):
        return bool(
            self.compare_at_price
            and self.compare_at_price > self.selling_price
        )

    @property
    def discount_percent(self):
        if not self.is_on_sale:
            return 0
        return round(
            (self.compare_at_price - self.selling_price)
            / self.compare_at_price
            * 100
        )

    def kind_label(self):
        return dict(PRODUCT_KIND).get(self.kind, self.kind)

    @property
    def is_service(self):
        return self.kind == "SERVICE"

    @property
    def tracks_stock(self):
        return self.kind in ("ITEM", "FINISHED")

    @property
    def gross_margin(self):
        if self.selling_price:
            return (self.selling_price - self.cost_price) / self.selling_price * 100
        return 0


class ProductImage(BaseModel):
    """Additional storefront images for a product (shown as a gallery)."""

    class Meta:
        ordering = ("sort_order", "id")
        verbose_name = "product image"
        verbose_name_plural = "product images"

    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="gallery"
    )
    image = models.ImageField(upload_to="catalog/products/gallery/")
    alt_text = models.CharField(
        max_length=200,
        blank=True,
        help_text="Describe the image for screen readers and search engines.",
    )
    sort_order = models.PositiveIntegerField(default=0)

    def __str__(self):
        return self.alt_text or f"Image for {self.product}"