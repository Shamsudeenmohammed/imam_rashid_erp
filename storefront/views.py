"""Public storefront views."""

import json
import logging
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.views.generic import DetailView, FormView, ListView, TemplateView

from catalog.models import Product

from .cart import Cart, MAX_QUANTITY
from .forms import (
    CONTACT_SUBJECT_SUGGESTIONS,
    CheckoutForm,
    ContactForm,
    NewsletterForm,
    TrackOrderForm,
)
from .models import ContactMessage, NewsletterSubscriber, OnlineOrder, StoreProfile
from .messaging import notify_contact, notify_newsletter
from .paystack import (
    PaystackError,
    amount_to_subunit,
    demo_mode,
    initialize_transaction,
    is_configured,
    verify_transaction,
    verify_webhook_signature,
)
from .selectors import featured_products, published_products, storefront_categories
from .services import (
    create_online_order,
    find_order_by_paystack_reference,
    mark_order_failed,
    mark_order_paid,
    order_payment_reference,
)

logger = logging.getLogger(__name__)

__all__ = [
    "HomeView",
    "ShopView",
    "ProductDetailView",
    "AboutView",
    "ContactView",
    "NewsletterSubscribeView",
    "CartView",
    "AddToCartView",
    "UpdateCartView",
    "RemoveCartView",
    "CheckoutView",
    "PaymentView",
    "PaymentInitializeView",
    "DemoPaymentView",
    "PaystackCallbackView",
    "PaymentFailedView",
    "OrderDetailView",
    "TrackOrderView",
    "paystack_webhook",
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _is_ajax(request):
    return (
        request.headers.get("x-requested-with") == "XMLHttpRequest"
        or request.POST.get("ajax") == "1"
    )


def _safe_next(request, fallback):
    candidate = (
        request.POST.get("next")
        or request.GET.get("next")
        or request.META.get("HTTP_REFERER")
    )
    if candidate and url_has_allowed_host_and_scheme(
        candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return fallback


def _parse_quantity(value, default=1):
    try:
        quantity = int(value)
    except (TypeError, ValueError):
        quantity = default
    return max(1, min(quantity, MAX_QUANTITY))


def _cart_json(cart, **extra):
    payload = {
        "ok": True,
        "cart_count": cart.total_quantity,
        "unique_count": cart.unique_count,
        "subtotal": f"{cart.subtotal:.2f}",
    }
    payload.update(extra)
    return payload


def _failure_redirect(order, reason):
    url = reverse("storefront:payment_failed", args=[order.reference])
    return redirect(f"{url}?{urlencode({'reason': reason})}")


# ---------------------------------------------------------------------------
# Catalogue pages
# ---------------------------------------------------------------------------


class HomeView(TemplateView):
    template_name = "storefront/home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        profile = StoreProfile.load()
        products = published_products(profile)
        context["profile"] = profile
        context["featured"] = featured_products(profile, limit=8)
        context["categories"] = list(storefront_categories(profile)[:6])
        context["total_products"] = products.count()
        context["new_products"] = list(products.order_by("-created_at", "name")[:4])
        return context


class ShopView(ListView):
    template_name = "storefront/shop.html"
    context_object_name = "products"
    paginate_by = 12

    def get_queryset(self):
        if hasattr(self, "_queryset"):
            return self._queryset

        profile = StoreProfile.load()
        queryset = published_products(profile)
        query = self.request.GET.get("q", "").strip()
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query)
                | Q(description__icontains=query)
                | Q(code__icontains=query)
                | Q(category__name__icontains=query)
            )

        category = self.request.GET.get("category", "").strip()
        if category.isdigit():
            queryset = queryset.filter(category_id=int(category))

        sort = self.request.GET.get("sort", "featured")
        if sort == "price_asc":
            queryset = queryset.order_by("selling_price", "name")
        elif sort == "price_desc":
            queryset = queryset.order_by("-selling_price", "name")
        elif sort == "newest":
            queryset = queryset.order_by("-created_at", "name")
        elif sort == "name":
            queryset = queryset.order_by("name")
        else:
            sort = "featured"
            queryset = queryset.order_by("-is_featured", "-created_at", "name")

        self._queryset = queryset
        self._profile = profile
        self._sort = sort
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        queryset = self.get_queryset()
        profile = self._profile
        category = self.request.GET.get("category", "").strip()
        context.update(
            {
                "profile": profile,
                "categories": list(storefront_categories(profile)),
                "q": self.request.GET.get("q", "").strip(),
                "selected_category": int(category) if category.isdigit() else None,
                "sort": self._sort,
                "sort_options": [
                    ("featured", "Featured first"),
                    ("newest", "Newest arrivals"),
                    ("price_asc", "Price: low to high"),
                    ("price_desc", "Price: high to low"),
                    ("name", "Name: A to Z"),
                ],
                "result_count": queryset.count(),
                "total_products": published_products(profile).count(),
                "has_filters": bool(
                    self.request.GET.get("q")
                    or self.request.GET.get("category")
                    or self.request.GET.get("sort")
                ),
            }
        )
        return context


class ProductDetailView(DetailView):
    model = Product
    template_name = "storefront/product_detail.html"
    context_object_name = "product"

    def get_queryset(self):
        return published_products(StoreProfile.load())

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        profile = StoreProfile.load()
        product = self.object
        related = []
        if product.category_id:
            related = list(
                published_products(profile)
                .filter(category_id=product.category_id)
                .exclude(pk=product.pk)[:4]
            )
        if len(related) < 4:
            exclude_ids = [product.pk] + [item.pk for item in related]
            related += list(
                published_products(profile)
                .exclude(pk__in=exclude_ids)
                .order_by("-created_at", "name")[: 4 - len(related)]
            )
        cart = Cart(self.request)
        context.update(
            {
                "profile": profile,
                "related_products": related,
                "gallery": product.gallery.all(),
                "cart_quantity": cart.quantity_of(product.pk),
                "max_quantity": MAX_QUANTITY,
                "is_quote_only": product.selling_price is None
                or product.selling_price <= 0,
            }
        )
        return context


class AboutView(TemplateView):
    template_name = "storefront/about.html"


class ContactView(FormView):
    template_name = "storefront/contact.html"
    form_class = ContactForm

    def get_initial(self):
        initial = super().get_initial()
        subject = (self.request.GET.get("subject") or "").strip()
        if subject:
            initial["subject"] = subject[:200]
        return initial

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["profile"] = StoreProfile.load()
        context["contact_subjects"] = list(CONTACT_SUBJECT_SUGGESTIONS)
        return context

    def form_valid(self, form):
        data = form.cleaned_data.copy()
        data.pop("website", None)
        message = ContactMessage.objects.create(**data)
        messages.success(
            self.request,
            "Thanks for reaching out — we've received your message and will reply shortly.",
        )
        profile = StoreProfile.load()
        try:
            notify_contact(
                message,
                to_email=profile.display_email,
                to_phone=profile.display_phone,
            )
        except Exception as exc:
            logger.warning("SailUp contact notification failed: %s", exc)
        return redirect("storefront:contact")


class NewsletterSubscribeView(View):
    def post(self, request):
        form = NewsletterForm(request.POST)
        next_url = _safe_next(request, reverse("storefront:home"))
        if not form.is_valid():
            messages.error(request, "Please enter a valid email address.")
            return redirect(next_url)

        email = form.cleaned_data["email"]
        subscriber, created = NewsletterSubscriber.objects.get_or_create(
            email=email, defaults={"is_active": True}
        )
        if not created and not subscriber.is_active:
            subscriber.is_active = True
            subscriber.save(update_fields=["is_active", "updated_at"])
            created = True

        if created:
            messages.success(request, "You're on the list — watch your inbox.")
            try:
                notify_newsletter(subscriber.email)
            except Exception as exc:
                logger.warning("SailUp newsletter notification failed: %s", exc)
        else:
            messages.info(request, "You're already subscribed. Thanks for the love!")
        return redirect(next_url)


# ---------------------------------------------------------------------------
# Cart
# ---------------------------------------------------------------------------


class CartView(TemplateView):
    template_name = "storefront/cart.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        profile = StoreProfile.load()
        cart = Cart(self.request)
        lines = cart.lines
        subtotal = cart.subtotal
        context.update(
            {
                "profile": profile,
                "cart": cart,
                "lines": lines,
                "subtotal": subtotal,
                "delivery_estimate": profile.delivery_fee_for(subtotal),
                "estimated_total": subtotal + profile.delivery_fee_for(subtotal),
                "free_delivery_remaining": profile.free_delivery_remaining(subtotal),
                "recommended": list(
                    published_products(profile)
                    .exclude(pk__in=cart.product_ids())
                    .order_by("-created_at", "name")[:4]
                ),
            }
        )
        return context


class AddToCartView(View):
    def post(self, request, product_id):
        product = get_object_or_404(
            Product, pk=product_id, is_active=True, show_in_store=True
        )
        quantity = _parse_quantity(request.POST.get("quantity", 1))
        action = request.POST.get("action", "add")
        cart = Cart(request)
        try:
            cart.add(product, quantity)
        except ValidationError as exc:
            message = exc.messages[0] if exc.messages else str(exc)
            if _is_ajax(request):
                return JsonResponse({"ok": False, "message": message}, status=400)
            messages.error(request, message)
            return redirect(_safe_next(request, reverse("storefront:cart")))

        message = f"{product.name} added to your cart."
        if action == "buy":
            messages.success(request, message)
            return redirect("storefront:checkout")

        if _is_ajax(request):
            return JsonResponse(
                _cart_json(
                    cart,
                    message=message,
                    product_name=product.name,
                    redirect_url=reverse("storefront:cart"),
                )
            )

        messages.success(request, message)
        return redirect(_safe_next(request, reverse("storefront:cart")))


class UpdateCartView(View):
    def post(self, request):
        try:
            product_id = int(request.POST.get("product_id", ""))
        except (TypeError, ValueError):
            if _is_ajax(request):
                return JsonResponse(
                    {"ok": False, "message": "Invalid cart item."}, status=400
                )
            return redirect("storefront:cart")

        cart = Cart(request)
        current = cart.quantity_of(product_id)
        delta = request.POST.get("delta")
        if delta is not None:
            try:
                quantity = current + int(delta)
            except (TypeError, ValueError):
                quantity = current
        else:
            quantity = _parse_quantity(request.POST.get("quantity", current), current)
        cart.set_quantity(product_id, quantity)

        removed = cart.quantity_of(product_id) == 0
        line = next(
            (item for item in cart.lines if item.product.pk == product_id), None
        )
        if _is_ajax(request):
            return JsonResponse(
                _cart_json(
                    cart,
                    removed=removed,
                    product_id=product_id,
                    quantity=cart.quantity_of(product_id),
                    line_total=f"{line.line_total:.2f}" if line else "0.00",
                    message="Removed from your cart." if removed else "",
                )
            )
        if removed:
            messages.info(request, "Item removed from your cart.")
        return redirect("storefront:cart")


class RemoveCartView(View):
    def post(self, request):
        try:
            product_id = int(request.POST.get("product_id", ""))
        except (TypeError, ValueError):
            if _is_ajax(request):
                return JsonResponse(
                    {"ok": False, "message": "Invalid cart item."}, status=400
                )
            return redirect("storefront:cart")

        cart = Cart(request)
        cart.remove(product_id)
        if _is_ajax(request):
            return JsonResponse(
                _cart_json(
                    cart,
                    removed=True,
                    product_id=product_id,
                    message="Removed from your cart.",
                )
            )
        messages.info(request, "Item removed from your cart.")
        return redirect("storefront:cart")


# ---------------------------------------------------------------------------
# Checkout & payment
# ---------------------------------------------------------------------------


class CheckoutView(FormView):
    template_name = "storefront/checkout.html"
    form_class = CheckoutForm

    def dispatch(self, request, *args, **kwargs):
        self.profile = StoreProfile.load()
        self.cart = Cart(request)
        if not self.cart.lines:
            messages.info(request, "Your cart is empty — add a product to continue.")
            return redirect("storefront:cart")
        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        initial = super().get_initial()
        saved = self.request.session.get("storefront_customer")
        if isinstance(saved, dict):
            for key in ("customer_name", "email", "phone", "address", "city"):
                if saved.get(key):
                    initial[key] = saved[key]
        return initial

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        lines = self.cart.lines
        subtotal = self.cart.subtotal
        context.update(
            {
                "profile": self.profile,
                "cart": self.cart,
                "lines": lines,
                "subtotal": subtotal,
                "delivery_fee": self.profile.delivery_fee_for(subtotal),
                "free_delivery_remaining": self.profile.free_delivery_remaining(
                    subtotal
                ),
                "total": subtotal + self.profile.delivery_fee_for(subtotal),
            }
        )
        return context

    def form_valid(self, form):
        try:
            order = create_online_order(
                cart=self.cart,
                data=form.cleaned_data,
                profile=self.profile,
            )
        except ValidationError as exc:
            form.add_error(None, exc.messages[0] if exc.messages else str(exc))
            return self.form_invalid(form)

        self.cart.clear()
        self.request.session["storefront_customer"] = {
            "customer_name": form.cleaned_data["customer_name"],
            "email": form.cleaned_data["email"],
            "phone": form.cleaned_data["phone"],
            "address": form.cleaned_data.get("address", ""),
            "city": form.cleaned_data.get("city", ""),
        }
        messages.success(
            self.request,
            f"Order {order.reference} created. Complete your secure payment below.",
        )
        return redirect("storefront:payment", reference=order.reference)


class PaymentView(TemplateView):
    template_name = "storefront/payment.html"

    def dispatch(self, request, *args, **kwargs):
        self.order = get_object_or_404(
            OnlineOrder, reference=self.kwargs["reference"]
        )
        if self.order.status == "PAID":
            url = reverse("storefront:order_detail", args=[self.order.reference])
            return redirect(f"{url}?celebrate=1")
        if self.order.status == "CANCELLED":
            return redirect("storefront:payment_failed", reference=self.order.reference)
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "profile": StoreProfile.load(),
                "order": self.order,
                "items": self.order.items.all(),
                "paystack_ready": is_configured(),
                "demo_mode": demo_mode(),
                "amount_subunit": amount_to_subunit(self.order.total),
            }
        )
        return context


class PaymentInitializeView(View):
    def post(self, request, reference):
        order = get_object_or_404(OnlineOrder, reference=reference)
        if order.status == "PAID":
            url = reverse("storefront:order_detail", args=[order.reference])
            return redirect(f"{url}?celebrate=1")
        if order.status == "CANCELLED":
            return redirect("storefront:payment_failed", reference=order.reference)
        if not is_configured():
            messages.error(
                request,
                "Paystack is not configured yet. Add PAYSTACK_SECRET_KEY to the environment.",
            )
            return redirect("storefront:payment", reference=order.reference)

        paystack_reference = order_payment_reference(order)
        callback_url = request.build_absolute_uri(
            reverse("storefront:paystack_callback")
        )
        metadata = {
            "order_reference": order.reference,
            "customer_name": order.customer_name,
            "customer_phone": order.phone,
        }
        try:
            data = initialize_transaction(
                email=order.email,
                amount=amount_to_subunit(order.total),
                reference=paystack_reference,
                callback_url=callback_url,
                metadata=metadata,
                currency=order.currency,
            )
        except PaystackError as exc:
            logger.warning("Paystack initialize failed for %s: %s", order.reference, exc)
            messages.error(request, f"Could not start payment: {exc}")
            return redirect("storefront:payment", reference=order.reference)

        authorization_url = data.get("authorization_url")
        if not authorization_url:
            messages.error(
                request,
                "Paystack did not return a payment link. Please try again.",
            )
            return redirect("storefront:payment", reference=order.reference)

        order.paystack_reference = data.get("reference") or paystack_reference
        order.save(update_fields=["paystack_reference", "updated_at"])
        return redirect(authorization_url)


class DemoPaymentView(View):
    def post(self, request, reference):
        if not demo_mode():
            raise Http404
        order = get_object_or_404(OnlineOrder, reference=reference)
        if order.status == "PAID":
            url = reverse("storefront:order_detail", args=[order.reference])
            return redirect(f"{url}?celebrate=1")
        mark_order_paid(
            order,
            reference=f"DEMO-{order.reference}",
            channel="demo",
            source="demo",
        )
        messages.success(
            request,
            "Demo payment successful. This order is now marked as paid.",
        )
        url = reverse("storefront:order_detail", args=[order.reference])
        return redirect(f"{url}?celebrate=1")


class PaystackCallbackView(View):
    def get(self, request):
        reference = request.GET.get("reference") or request.GET.get("trxref")
        if not reference:
            messages.error(request, "The payment reference is missing.")
            return redirect("storefront:home")
        if not is_configured():
            messages.error(request, "Paystack is not configured.")
            return redirect("storefront:home")

        order = find_order_by_paystack_reference(reference)
        try:
            data = verify_transaction(reference)
        except PaystackError as exc:
            logger.warning("Paystack verify failed for %s: %s", reference, exc)
            if order is not None:
                return _failure_redirect(order, str(exc))
            messages.error(request, f"We could not verify that payment: {exc}")
            return redirect("storefront:home")

        metadata = data.get("metadata") or {}
        order = find_order_by_paystack_reference(reference, metadata) or order
        if order is None:
            messages.error(
                request,
                "We verified the payment but could not find the matching order. Please contact us.",
            )
            return redirect("storefront:home")

        if data.get("status") != "success":
            mark_order_failed(order)
            return _failure_redirect(
                order,
                "Paystack reports that this payment was not successful. You can try again.",
            )

        expected = amount_to_subunit(order.total)
        actual = int(data.get("amount") or 0)
        if actual != expected:
            logger.warning(
                "Paystack amount mismatch for %s: expected %s, got %s",
                order.reference,
                expected,
                actual,
            )
            mark_order_failed(order)
            return _failure_redirect(
                order,
                "The paid amount did not match the order total. Please contact us before trying again.",
            )

        currency = data.get("currency")
        if currency and currency != order.currency:
            mark_order_failed(order)
            return _failure_redirect(
                order,
                "The payment currency did not match the order. Please contact us.",
            )

        mark_order_paid(
            order,
            reference=reference,
            channel=data.get("channel", ""),
            source="callback",
        )
        messages.success(request, "Payment received — thank you!")
        url = reverse("storefront:order_detail", args=[order.reference])
        return redirect(f"{url}?celebrate=1")


class PaymentFailedView(TemplateView):
    template_name = "storefront/payment_failed.html"

    def dispatch(self, request, *args, **kwargs):
        self.order = get_object_or_404(
            OnlineOrder, reference=self.kwargs["reference"]
        )
        if self.order.status == "PAID":
            url = reverse("storefront:order_detail", args=[self.order.reference])
            return redirect(f"{url}?celebrate=1")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "profile": StoreProfile.load(),
                "order": self.order,
                "reason": self.request.GET.get("reason", ""),
            }
        )
        return context


# ---------------------------------------------------------------------------
# Receipts & tracking
# ---------------------------------------------------------------------------


class OrderDetailView(DetailView):
    model = OnlineOrder
    template_name = "storefront/order_detail.html"
    context_object_name = "order"
    slug_field = "reference"
    slug_url_kwarg = "reference"

    def get_queryset(self):
        return OnlineOrder.objects.select_related(
            "organization", "branch", "partner", "invoice", "payment"
        ).prefetch_related("items")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["profile"] = StoreProfile.load()
        context["items"] = self.object.items.all()
        context["celebrate"] = self.request.GET.get("celebrate") == "1"
        return context


class TrackOrderView(FormView):
    template_name = "storefront/order_track.html"
    form_class = TrackOrderForm

    def get_initial(self):
        initial = super().get_initial()
        reference = (self.request.GET.get("reference") or "").strip()
        if reference:
            initial["reference"] = reference
        return initial

    def form_valid(self, form):
        reference = form.cleaned_data["reference"]
        order = OnlineOrder.objects.filter(reference=reference).first()
        if order is None:
            form.add_error(
                "reference",
                "We couldn't find an order with that reference. Please check and try again.",
            )
            return self.form_invalid(form)
        return redirect("storefront:order_detail", reference=order.reference)


# ---------------------------------------------------------------------------
# Paystack webhook
# ---------------------------------------------------------------------------


@csrf_exempt
@require_POST
def paystack_webhook(request):
    secret = getattr(settings, "PAYSTACK_SECRET_KEY", "")
    if not secret:
        return JsonResponse({"detail": "Paystack is not configured."}, status=503)

    signature = request.headers.get("X-Paystack-Signature") or request.META.get(
        "HTTP_X_PAYSTACK_SIGNATURE", ""
    )
    if not verify_webhook_signature(request.body, signature):
        logger.warning("Rejected Paystack webhook with an invalid signature.")
        return JsonResponse({"detail": "Invalid signature."}, status=401)

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({"detail": "Invalid JSON."}, status=400)

    event = payload.get("event")
    data = payload.get("data") or {}
    reference = data.get("reference") or ""
    order = find_order_by_paystack_reference(reference, data.get("metadata"))

    if event != "charge.success" or order is None:
        return JsonResponse({"status": "ignored"})

    if order.status == "PAID":
        return JsonResponse({"status": "already-paid"})

    expected = amount_to_subunit(order.total)
    actual = int(data.get("amount") or 0)
    currency = data.get("currency")
    if actual != expected or (currency and currency != order.currency):
        logger.warning(
            "Paystack webhook mismatch for %s (expected %s %s, got %s %s)",
            order.reference,
            expected,
            order.currency,
            actual,
            currency,
        )
        return JsonResponse({"status": "ignored", "reason": "amount/currency mismatch"})

    try:
        mark_order_paid(
            order,
            reference=reference,
            channel=data.get("channel", ""),
            source="webhook",
        )
    except Exception:
        logger.exception("Paystack webhook could not process order %s", order.reference)
        return JsonResponse({"detail": "Processing failed."}, status=500)

    return JsonResponse({"status": "ok"})
