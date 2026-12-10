"""Storefront tests: catalogue, cart, checkout, Paystack and messaging."""

import hashlib
import hmac
import json
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from audit.models import AuditLog
from catalog.models import Category, Product
from organizations.models import Branch, Organization
from partners.models import Partner
from sales.models import Invoice, Payment, SalesOrder

from .models import (
    ContactMessage,
    NewsletterSubscriber,
    OnlineOrder,
    OnlineOrderItem,
    StoreProfile,
)
from .templatetags.storefront_extras import clean_title
from .messaging import (
    SailUpError,
    notify_contact,
    notify_newsletter,
    notify_order_failed,
    notify_order_paid,
    send_email,
    send_sms,
)
from .paystack import (
    PaystackError,
    amount_to_subunit,
    demo_mode,
    initialize_transaction,
)


class StorefrontTestCase(TestCase):
    """Shared catalogue fixture for every storefront test."""

    def setUp(self):
        self.organization = Organization.objects.create(
            name="YADA Print Studio",
            currency="GHS",
            phone="0302000000",
            email="hello@example.com",
            address="12 Studio Road, Northern",
        )
        self.branch = Branch.objects.create(
            organization=self.organization, name="Northern Studio", code="NOR-01"
        )
        self.category = Category.objects.create(
            organization=self.organization, name="Papers"
        )
        self.product = Product.objects.create(
            organization=self.organization,
            category=self.category,
            name="A4 Sheet",
            code="A4-001",
            description="Bright white A4 sheets for everyday printing.",
            unit="sheet",
            cost_price=Decimal("1.00"),
            selling_price=Decimal("2.00"),
            is_featured=True,
        )
        self.profile = StoreProfile.objects.create(
            organization=self.organization,
            branch=self.branch,
            delivery_fee=Decimal("25.00"),
            free_delivery_threshold=Decimal("500.00"),
        )

    # -- helpers ---------------------------------------------------------
    def add_to_cart(self, quantity=2, product=None):
        product = product or self.product
        return self.client.post(
            reverse("storefront:cart_add", args=[product.pk]),
            {"quantity": quantity, "next": reverse("storefront:cart")},
        )

    def make_order(self, *, reference="WEB-TEST-0001", status="PENDING", **extra):
        order = OnlineOrder.objects.create(
            organization=self.organization,
            branch=self.branch,
            reference=reference,
            customer_name="Ama Mensah",
            email="ama@example.com",
            phone="0240000000",
            delivery_method="PICKUP",
            subtotal=Decimal("4.00"),
            delivery_fee=Decimal("0.00"),
            total=Decimal("4.00"),
            status=status,
            **extra,
        )
        OnlineOrderItem.objects.create(
            order=order,
            product=self.product,
            name=self.product.name,
            sku=self.product.code,
            unit=self.product.unit,
            unit_price=Decimal("2.00"),
            quantity=2,
        )
        return order

    def checkout_payload(self, **overrides):
        data = {
            "customer_name": "Ama Mensah",
            "email": "ama@example.com",
            "phone": "0240000000",
            "delivery_method": "PICKUP",
            "address": "",
            "city": "",
            "notes": "Please call before delivery.",
            "website": "",
        }
        data.update(overrides)
        return data


class CataloguePageTests(StorefrontTestCase):
    def test_home_renders_catalogue_and_categories(self):
        response = self.client.get(reverse("storefront:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "A4 Sheet")
        self.assertContains(response, "Papers")

    def test_shop_lists_and_searches_products(self):
        response = self.client.get(reverse("storefront:shop"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "A4 Sheet")

        response = self.client.get(reverse("storefront:shop"), {"q": "A4"})
        self.assertContains(response, "A4 Sheet")

        response = self.client.get(reverse("storefront:shop"), {"q": "nothing"})
        self.assertNotContains(response, "A4 Sheet")

    def test_shop_filters_by_category(self):
        response = self.client.get(
            reverse("storefront:shop"), {"category": self.category.pk}
        )
        self.assertContains(response, "A4 Sheet")
        self.assertEqual(response.context["selected_category"], self.category.pk)

    def test_product_detail_renders_and_slug_is_generated(self):
        self.assertEqual(self.product.slug, "a4-sheet")
        response = self.client.get(
            reverse("storefront:product_detail", args=[self.product.slug])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Bright white A4 sheets")

    def test_static_pages_render(self):
        for name in ("storefront:about", "storefront:contact", "storefront:order_track"):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 200, name)

    def test_storefront_is_root_and_dashboard_is_separate(self):
        self.assertEqual(reverse("storefront:home"), "/")
        self.assertEqual(reverse("accounts:dashboard"), "/dashboard/")
        response = self.client.get("/dashboard/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class SoftwareAndHardwareCatalogTests(StorefrontTestCase):
    """The store now also sells software services and computer hardware."""

    def setUp(self):
        super().setUp()
        self.tech_category = Category.objects.create(
            organization=self.organization, name="Laptops & Computers"
        )

    def _make_software_service(self):
        return Product.objects.create(
            organization=self.organization,
            category=self.category,
            kind="SERVICE",
            name="Custom Business Software",
            code="SW-TEST-001",
            description="A tailored system built for the business.",
            unit="project",
            cost_price=Decimal("0.00"),
            selling_price=Decimal("0.00"),
            is_featured=True,
        )

    def _make_hardware(self, **overrides):
        defaults = {
            "organization": self.organization,
            "category": self.tech_category,
            "kind": "FINISHED",
            "name": "Laptop   Developer Ultrabook 14",
            "code": "LAP-TEST-001",
            "description": "Developer laptop with a fast SSD and 16GB RAM.",
            "unit": "pcs",
            "cost_price": Decimal("980.00"),
            "selling_price": Decimal("1299.00"),
            "badge": "New",
        }
        defaults.update(overrides)
        return Product.objects.create(**defaults)

    def test_shop_lists_software_services_and_hardware(self):
        software = self._make_software_service()
        laptop = self._make_hardware()

        response = self.client.get(reverse("storefront:shop"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, clean_title(software.name))
        self.assertContains(response, clean_title(laptop.name))

    def test_quote_only_software_service_renders_quote_flow(self):
        software = self._make_software_service()

        response = self.client.get(
            reverse("storefront:product_detail", args=[software.slug])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Custom quote")
        self.assertContains(response, "Request a quote")

    def test_priced_hardware_product_is_addable_to_cart(self):
        laptop = self._make_hardware()

        response = self.client.post(
            reverse("storefront:cart_add", args=[laptop.pk]),
            {"quantity": 1},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["subtotal"], "1299.00")
        self.assertEqual(payload["cart_count"], 1)


class CartTests(StorefrontTestCase):
    def test_add_to_cart_ajax_returns_totals(self):
        response = self.client.post(
            reverse("storefront:cart_add", args=[self.product.pk]),
            {"quantity": 2},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["cart_count"], 2)
        self.assertEqual(payload["subtotal"], "4.00")

        cart = self.client.session["storefront_cart"]
        self.assertEqual(cart[str(self.product.pk)], 2)

    def test_add_increments_existing_line(self):
        self.add_to_cart(1)
        self.add_to_cart(2)
        cart = self.client.session["storefront_cart"]
        self.assertEqual(cart[str(self.product.pk)], 3)

    def test_cart_page_shows_line_and_summary(self):
        self.add_to_cart(2)
        response = self.client.get(reverse("storefront:cart"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "A4 Sheet")
        self.assertContains(response, "GHS 4.00")

    def test_update_and_remove_cart_line(self):
        self.add_to_cart(2)
        response = self.client.post(
            reverse("storefront:cart_update"),
            {"product_id": self.product.pk, "quantity": 5},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        payload = response.json()
        self.assertEqual(payload["quantity"], 5)
        self.assertEqual(payload["subtotal"], "10.00")

        response = self.client.post(
            reverse("storefront:cart_remove"),
            {"product_id": self.product.pk},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        payload = response.json()
        self.assertTrue(payload["removed"])
        self.assertEqual(payload["cart_count"], 0)

    def test_quote_only_product_cannot_be_added(self):
        self.product.selling_price = Decimal("0.00")
        self.product.save(update_fields=["selling_price", "updated_at"])

        response = self.client.post(
            reverse("storefront:cart_add", args=[self.product.pk]),
            {"quantity": 1},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["ok"])

    def test_quantity_is_clamped(self):
        response = self.client.post(
            reverse("storefront:cart_add", args=[self.product.pk]),
            {"quantity": 500},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(response.json()["cart_count"], 99)


@override_settings(
    DEBUG=True,
    STOREFRONT_DEMO_PAYMENTS=True,
    PAYSTACK_SECRET_KEY="",
)
class DemoCheckoutTests(StorefrontTestCase):
    def test_demo_mode_is_available_without_keys(self):
        self.assertTrue(demo_mode())

    def test_checkout_creates_pending_order_and_clears_cart(self):
        self.add_to_cart(2)
        response = self.client.post(
            reverse("storefront:checkout"), self.checkout_payload()
        )
        self.assertEqual(response.status_code, 302)

        order = OnlineOrder.objects.get()
        self.assertEqual(order.status, "PENDING")
        self.assertEqual(order.subtotal, Decimal("4.00"))
        self.assertEqual(order.delivery_fee, Decimal("0.00"))
        self.assertEqual(order.total, Decimal("4.00"))
        self.assertEqual(order.items.count(), 1)
        self.assertEqual(order.items.first().quantity, 2)
        self.assertEqual(order.branch, self.branch)
        self.assertEqual(response.url, reverse("storefront:payment", args=[order.reference]))
        self.assertEqual(self.client.session["storefront_cart"], {})

    def test_delivery_checkout_adds_delivery_fee(self):
        self.add_to_cart(2)
        response = self.client.post(
            reverse("storefront:checkout"),
            self.checkout_payload(
                delivery_method="DELIVERY",
                address="1 High Street",
                city="Northern",
            ),
        )
        self.assertEqual(response.status_code, 302)
        order = OnlineOrder.objects.get()
        self.assertEqual(order.delivery_fee, Decimal("25.00"))
        self.assertEqual(order.total, Decimal("29.00"))

    def test_delivery_requires_address(self):
        self.add_to_cart(2)
        response = self.client.post(
            reverse("storefront:checkout"),
            self.checkout_payload(delivery_method="DELIVERY", address="", city=""),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please enter the address")
        self.assertFalse(OnlineOrder.objects.exists())

    def test_empty_cart_redirects_to_cart(self):
        response = self.client.get(reverse("storefront:checkout"))
        self.assertRedirects(response, reverse("storefront:cart"))

    def test_demo_payment_marks_order_paid_and_posts_to_erp(self):
        self.add_to_cart(2)
        self.client.post(reverse("storefront:checkout"), self.checkout_payload())
        order = OnlineOrder.objects.get()

        response = self.client.post(
            reverse("storefront:payment_demo", args=[order.reference])
        )
        self.assertEqual(response.status_code, 302)

        order.refresh_from_db()
        self.assertEqual(order.status, "PAID")
        self.assertIsNotNone(order.paid_at)
        self.assertEqual(order.payment_channel, "demo")
        self.assertEqual(order.paystack_reference, f"DEMO-{order.reference}")

        partner = Partner.objects.get(email="ama@example.com")
        self.assertEqual(partner.organization, self.organization)
        self.assertEqual(order.partner, partner)
        self.assertIsNotNone(order.sales_order)
        self.assertIsNotNone(order.invoice)
        self.assertIsNotNone(order.payment)
        self.assertEqual(order.invoice.status, "PAID")
        self.assertEqual(order.payment.amount, Decimal("4.00"))
        self.assertIn("Stock was not allocated automatically", order.erp_note)

    def test_paid_order_posting_is_idempotent(self):
        self.add_to_cart(2)
        self.client.post(reverse("storefront:checkout"), self.checkout_payload())
        order = OnlineOrder.objects.get()

        self.client.post(reverse("storefront:payment_demo", args=[order.reference]))
        self.client.post(reverse("storefront:payment_demo", args=[order.reference]))

        self.assertEqual(SalesOrder.objects.count(), 1)
        self.assertEqual(Invoice.objects.count(), 1)
        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(
            AuditLog.objects.filter(model="sales.Payment").count(), 1
        )

    def test_payment_page_redirects_paid_order_to_receipt(self):
        order = self.make_order(status="PAID")
        response = self.client.get(reverse("storefront:payment", args=[order.reference]))
        self.assertEqual(response.status_code, 302)
        self.assertIn("celebrate=1", response.url)


class PaystackClientTests(StorefrontTestCase):
    """Exercise the real standard-library Paystack HTTP client with a mocked transport."""

    @override_settings(
        PAYSTACK_SECRET_KEY="sk_test_real",
        PAYSTACK_BASE_URL="https://api.paystack.example",
    )
    @patch("storefront.paystack.urllib.request.urlopen")
    def test_initialize_transaction_sends_expected_request(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps(
            {
                "status": True,
                "data": {
                    "authorization_url": "https://paystack.example/auth/123",
                    "reference": "WEB-REAL-INIT-1-PAY",
                },
            }
        ).encode("utf-8")

        data = initialize_transaction(
            email="ama@example.com",
            amount=amount_to_subunit(Decimal("4.00")),
            reference="WEB-REAL-INIT-1-PAY",
            callback_url="https://store.example/payments/paystack/callback/",
            metadata={"order_reference": "WEB-REAL-INIT-1"},
            currency="GHS",
        )

        self.assertEqual(
            data.get("authorization_url"), "https://paystack.example/auth/123"
        )
        self.assertEqual(data.get("reference"), "WEB-REAL-INIT-1-PAY")
        urlopen.assert_called_once()
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.paystack.example/transaction/initialize")
        self.assertEqual(
            json.loads(request.data.decode("utf-8")),
            {
                "email": "ama@example.com",
                "amount": 400,
                "reference": "WEB-REAL-INIT-1-PAY",
                "callback_url": "https://store.example/payments/paystack/callback/",
                "metadata": {"order_reference": "WEB-REAL-INIT-1"},
                "currency": "GHS",
            },
        )
        self.assertEqual(
            request.headers["Authorization"], "Bearer sk_test_real"
        )


class SailUpMessagingTests(StorefrontTestCase):
    """Exercise the SailUp REST client and outbound notification helpers."""

    @override_settings(
        SAILUP_API_KEY="sailup_test",
        SAILUP_BASE_URL="https://api.sailup.example/v1",
        SAILUP_EMAIL_FROM="Acme <hello@acme.com>",
        SAILUP_SMS_FROM="Sail",
    )
    @patch("storefront.messaging.urllib.request.urlopen")
    def test_send_email_posts_expected_request(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps({"messages": [{"id": "email-1"}]}).encode(
            "utf-8"
        )

        result = send_email(
            to="customer@example.com",
            subject="Your order is confirmed",
            html="<p>Your order is confirmed.</p>",
            text="Your order is confirmed.",
            reply_to="support@acme.com",
            type="transactional",
            from_email="Acme <hello@acme.com>",
        )

        self.assertEqual(result, {"messages": [{"id": "email-1"}]})
        urlopen.assert_called_once()
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.sailup.example/v1/emails/")
        self.assertEqual(
            json.loads(request.data.decode("utf-8")),
            {
                "from": "Acme <hello@acme.com>",
                "to": "customer@example.com",
                "subject": "Your order is confirmed",
                "html": "<p>Your order is confirmed.</p>",
                "text": "Your order is confirmed.",
                "reply_to": "support@acme.com",
                "type": "transactional",
            },
        )

    @override_settings(
        SAILUP_API_KEY="sailup_test",
        SAILUP_BASE_URL="https://api.sailup.example/v1",
        SAILUP_SMS_FROM="Sail",
    )
    @patch("storefront.messaging.urllib.request.urlopen")
    def test_send_sms_posts_expected_request(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps({"messages": [{"id": "sms-1"}]}).encode(
            "utf-8"
        )

        result = send_sms(
            to="0240000000",
            body="Your YADA TECH X SMT order was received.",
            sender="Sail",
        )

        self.assertEqual(result, {"messages": [{"id": "sms-1"}]})
        urlopen.assert_called_once()
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.sailup.example/v1/sms/")
        self.assertEqual(
            json.loads(request.data.decode("utf-8")),
            {
                "from": "Sail",
                "to": ["0240000000"],
                "body": "Your YADA TECH X SMT order was received.",
            },
        )

    @override_settings(SAILUP_API_KEY="", SAILUP_BASE_URL="https://api.sailup.io/v1")
    def test_notify_contact_requires_sailup_configuration(self):
        with self.assertRaises(SailUpError):
            notify_contact(
                self._make_contact_message(),
                to_email="hello@example.com",
                to_phone="0240000000",
            )

    def _make_contact_message(self):
        from storefront.models import ContactMessage

        return ContactMessage(
            name="Ama Mensah",
            email="ama@example.com",
            phone="0240000000",
            subject="Custom software project",
            message="We need a booking system built for our business.",
        )

    @override_settings(
        SAILUP_API_KEY="sailup_test",
        SAILUP_BASE_URL="https://api.sailup.example/v1",
        SAILUP_EMAIL_FROM="Acme <hello@acme.com>",
        SAILUP_SMS_FROM="Sail",
    )
    @patch("storefront.messaging.urllib.request.urlopen")
    def test_notify_contact_sends_email_and_sms(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps({"messages": [{"id": "email-1"}, {"id": "sms-1"}]}).encode(
            "utf-8"
        )
        message = self._make_contact_message()

        notify_contact(
            message,
            to_email="hello@example.com",
            to_phone="0240000000",
        )

        self.assertEqual(urlopen.call_count, 2)
        first_request = urlopen.call_args_list[0].args[0]
        second_request = urlopen.call_args_list[1].args[0]
        self.assertEqual(first_request.full_url, "https://api.sailup.example/v1/emails/")
        self.assertEqual(second_request.full_url, "https://api.sailup.example/v1/sms/")

    @override_settings(
        SAILUP_API_KEY="sailup_test",
        SAILUP_BASE_URL="https://api.sailup.example/v1",
        SAILUP_EMAIL_FROM="Acme <hello@acme.com>",
        SAILUP_SMS_FROM="Sail",
    )
    @patch("storefront.messaging.urllib.request.urlopen")
    def test_notify_newsletter_posts_promotional_email(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps({"messages": [{"id": "news-1"}]}).encode("utf-8")

        result = notify_newsletter("subscriber@example.com")

        self.assertEqual(result, {"messages": [{"id": "news-1"}]})
        urlopen.assert_called_once()
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.sailup.example/v1/emails/")
        self.assertEqual(
            json.loads(request.data.decode("utf-8"))["type"], "promotional"
        )

    @override_settings(
        SAILUP_API_KEY="sailup_test",
        SAILUP_BASE_URL="https://api.sailup.example/v1",
        SAILUP_EMAIL_FROM="Acme <hello@acme.com>",
        SAILUP_SMS_FROM="Sail",
    )
    @patch("storefront.messaging.urllib.request.urlopen")
    def test_notify_order_paid_posts_email_and_sms(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps({"messages": [{"id": "email-1"}, {"id": "sms-1"}]}).encode(
            "utf-8"
        )
        self.order = self.make_order(reference="WEB-SAILUP-ORDER-1")

        notify_order_paid(self.order)

        self.assertEqual(urlopen.call_count, 2)
        first_request = urlopen.call_args_list[0].args[0]
        second_request = urlopen.call_args_list[1].args[0]
        self.assertEqual(first_request.full_url, "https://api.sailup.example/v1/emails/")
        self.assertEqual(second_request.full_url, "https://api.sailup.example/v1/sms/")

    @override_settings(
        SAILUP_API_KEY="sailup_test",
        SAILUP_BASE_URL="https://api.sailup.example/v1",
        SAILUP_EMAIL_FROM="Acme <hello@acme.com>",
        SAILUP_SMS_FROM="Sail",
    )
    @patch("storefront.messaging.urllib.request.urlopen")
    def test_notify_order_failed_posts_email_and_sms(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps({"messages": [{"id": "email-1"}, {"id": "sms-1"}]}).encode(
            "utf-8"
        )
        self.order = self.make_order(reference="WEB-SAILUP-ORDER-2")

        notify_order_failed(self.order, reason="Payment was not completed.")

        self.assertEqual(urlopen.call_count, 2)
        first_request = urlopen.call_args_list[0].args[0]
        second_request = urlopen.call_args_list[1].args[0]
        self.assertEqual(first_request.full_url, "https://api.sailup.example/v1/emails/")
        self.assertEqual(second_request.full_url, "https://api.sailup.example/v1/sms/")


@override_settings(PAYSTACK_SECRET_KEY="sk_test_storefront")
class PaymentInitializeViewTests(StorefrontTestCase):
    """The storefront must only hand customers off to Paystack after checking setup."""

    def setUp(self):
        super().setUp()
        self.order = self.make_order(reference="WEB-INIT-1")
        self.order.paystack_reference = "WEB-INIT-1-PAY"
        self.order.save(update_fields=["paystack_reference", "updated_at"])

    @patch("storefront.views.order_payment_reference")
    @patch("storefront.views.initialize_transaction")
    def test_initialize_posts_order_and_redirects_to_paystack(
        self, initialize, order_payment_reference
    ):
        order_payment_reference.return_value = "WEB-INIT-1-PAY-XYZ"
        initialize.return_value = {
            "authorization_url": "https://paystack.example/auth/123",
            "reference": "WEB-INIT-1-PAY-XYZ",
        }

        response = self.client.post(
            reverse("storefront:payment_initialize", args=[self.order.reference]),
            {},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "https://paystack.example/auth/123")
        initialize.assert_called_once()
        self.assertEqual(initialize.call_args.kwargs["amount"], amount_to_subunit(self.order.total))
        self.assertEqual(initialize.call_args.kwargs["reference"], "WEB-INIT-1-PAY-XYZ")
        self.assertEqual(
            initialize.call_args.kwargs["metadata"]["order_reference"],
            self.order.reference,
        )
        self.order.refresh_from_db()
        self.assertEqual(self.order.paystack_reference, "WEB-INIT-1-PAY-XYZ")

    @patch("storefront.views.initialize_transaction")
    def test_initialize_error_keeps_order_pending(self, initialize):
        initialize.side_effect = PaystackError("Paystack is unavailable.")
        response = self.client.post(
            reverse("storefront:payment_initialize", args=[self.order.reference]),
            {},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.url,
            reverse("storefront:payment", args=[self.order.reference]),
        )
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "PENDING")


@override_settings(PAYSTACK_SECRET_KEY="sk_test_storefront")
class PaystackCallbackTests(StorefrontTestCase):
    def setUp(self):
        super().setUp()
        self.order = self.make_order(reference="WEB-CALLBACK-1")
        self.order.paystack_reference = "WEB-CALLBACK-1-PAY"
        self.order.save(update_fields=["paystack_reference", "updated_at"])

    def callback(self, **params):
        data = {"reference": self.order.paystack_reference}
        data.update(params)
        return self.client.get(reverse("storefront:paystack_callback"), data)

    @patch("storefront.views.verify_transaction")
    def test_successful_callback_marks_order_paid(self, verify):
        verify.return_value = {
            "status": "success",
            "amount": amount_to_subunit(self.order.total),
            "currency": "GHS",
            "channel": "card",
            "metadata": {"order_reference": self.order.reference},
        }
        response = self.callback()
        self.assertEqual(response.status_code, 302)

        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "PAID")
        self.assertEqual(self.order.payment_channel, "card")
        self.assertIn("celebrate=1", response.url)

    @patch("storefront.views.verify_transaction")
    def test_amount_mismatch_marks_order_failed(self, verify):
        verify.return_value = {
            "status": "success",
            "amount": 100,
            "currency": "GHS",
            "metadata": {"order_reference": self.order.reference},
        }
        response = self.callback()
        self.assertEqual(response.status_code, 302)

        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "FAILED")
        self.assertIn(reverse("storefront:payment_failed", args=[self.order.reference]), response.url)

    @patch("storefront.views.verify_transaction")
    def test_failed_transaction_marks_order_failed(self, verify):
        verify.return_value = {
            "status": "failed",
            "amount": amount_to_subunit(self.order.total),
            "currency": "GHS",
            "metadata": {"order_reference": self.order.reference},
        }
        self.callback()
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "FAILED")

    @patch("storefront.views.verify_transaction")
    def test_verification_error_redirects_to_failure_page(self, verify):
        verify.side_effect = PaystackError("network down")
        response = self.callback()
        self.assertEqual(response.status_code, 302)
        self.assertIn(
            reverse("storefront:payment_failed", args=[self.order.reference]),
            response.url,
        )

    def test_missing_reference_redirects_home(self):
        response = self.client.get(reverse("storefront:paystack_callback"))
        self.assertRedirects(response, reverse("storefront:home"))


@override_settings(PAYSTACK_SECRET_KEY="sk_test_webhook")
class PaystackWebhookTests(StorefrontTestCase):
    def setUp(self):
        super().setUp()
        self.order = self.make_order(reference="WEB-WEBHOOK-1")
        self.order.paystack_reference = "WEB-WEBHOOK-1-PAY"
        self.order.save(update_fields=["paystack_reference", "updated_at"])
        self.secret = "sk_test_webhook"

    def post_webhook(self, payload, signature=None):
        body = json.dumps(payload)
        if signature is None:
            signature = hmac.new(
                self.secret.encode("utf-8"), body.encode("utf-8"), hashlib.sha512
            ).hexdigest()
        return self.client.post(
            reverse("storefront:paystack_webhook"),
            data=body,
            content_type="application/json",
            HTTP_X_PAYSTACK_SIGNATURE=signature,
        )

    def payload(self, **overrides):
        data = {
            "event": "charge.success",
            "data": {
                "reference": self.order.paystack_reference,
                "amount": amount_to_subunit(self.order.total),
                "currency": "GHS",
                "channel": "mobile_money",
                "metadata": {"order_reference": self.order.reference},
            },
        }
        data["data"].update(overrides)
        return data

    def test_valid_webhook_marks_order_paid(self):
        response = self.post_webhook(self.payload())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "PAID")
        self.assertEqual(self.order.payment_channel, "mobile_money")

    def test_invalid_signature_is_rejected(self):
        response = self.post_webhook(self.payload(), signature="bad-signature")
        self.assertEqual(response.status_code, 401)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "PENDING")

    def test_duplicate_webhook_does_not_post_twice(self):
        self.post_webhook(self.payload())
        response = self.post_webhook(self.payload())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "already-paid")
        self.assertEqual(Invoice.objects.count(), 1)
        self.assertEqual(Payment.objects.count(), 1)

    def test_webhook_amount_mismatch_is_ignored(self):
        response = self.post_webhook(self.payload(amount=1))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ignored")
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "PENDING")

    @override_settings(PAYSTACK_SECRET_KEY="")
    def test_webhook_without_secret_is_unavailable(self):
        response = self.post_webhook(self.payload())
        self.assertEqual(response.status_code, 503)


class ContactAndNewsletterTests(StorefrontTestCase):
    def test_contact_form_creates_message(self):
        response = self.client.post(
            reverse("storefront:contact"),
            {
                "name": "Kofi Boateng",
                "email": "kofi@example.com",
                "phone": "0200000000",
                "subject": "Quote for flyers",
                "message": "We need 500 A5 flyers for an event next month.",
                "website": "",
            },
        )
        self.assertRedirects(response, reverse("storefront:contact"))
        message = ContactMessage.objects.get()
        self.assertEqual(message.name, "Kofi Boateng")
        self.assertFalse(message.is_read)

    def test_contact_form_rejects_short_message(self):
        response = self.client.post(
            reverse("storefront:contact"),
            {
                "name": "Kofi",
                "email": "kofi@example.com",
                "subject": "Hi",
                "message": "Too short",
                "website": "",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(ContactMessage.objects.exists())

    def test_contact_form_accepts_software_subject(self):
        response = self.client.post(
            reverse("storefront:contact"),
            {
                "name": "Ama Mensah",
                "email": "ama@example.com",
                "phone": "0240000000",
                "subject": "Custom software project",
                "message": "We need a booking system built for our business.",
                "website": "",
            },
        )
        self.assertRedirects(response, reverse("storefront:contact"))
        message = ContactMessage.objects.get()
        self.assertEqual(message.subject, "Custom software project")
        self.assertEqual(message.email, "ama@example.com")

    def test_contact_page_lists_subject_suggestions(self):
        response = self.client.get(reverse("storefront:contact"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Software development project")
        self.assertContains(response, "CCTV installation or support")
        self.assertContains(response, "T-shirt printing / branded items")
        self.assertContains(response, "Laptop, gadget or accessory enquiry")

    def test_newsletter_subscribes_once(self):
        response = self.client.post(
            reverse("storefront:newsletter_subscribe"),
            {"email": "ama@example.com", "next": reverse("storefront:home")},
        )
        self.assertRedirects(response, reverse("storefront:home"))
        self.assertEqual(NewsletterSubscriber.objects.count(), 1)

        self.client.post(
            reverse("storefront:newsletter_subscribe"),
            {"email": "ama@example.com"},
        )
        self.assertEqual(NewsletterSubscriber.objects.count(), 1)

    def test_newsletter_rejects_invalid_email(self):
        response = self.client.post(
            reverse("storefront:newsletter_subscribe"), {"email": "not-an-email"}
        )
        self.assertRedirects(response, reverse("storefront:home"))
        self.assertFalse(NewsletterSubscriber.objects.exists())


class OrderTrackingTests(StorefrontTestCase):
    def test_track_order_redirects_to_receipt(self):
        order = self.make_order(reference="WEB-TRACK-1")
        response = self.client.post(
            reverse("storefront:order_track"), {"reference": "web-track-1"}
        )
        self.assertRedirects(
            response, reverse("storefront:order_detail", args=[order.reference])
        )

    def test_unknown_reference_shows_error(self):
        response = self.client.post(
            reverse("storefront:order_track"), {"reference": "WEB-NOPE"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "couldn&#x27;t find an order")

    def test_receipt_page_renders_order(self):
        order = self.make_order(reference="WEB-RECEIPT-1")
        response = self.client.get(
            reverse("storefront:order_detail", args=[order.reference])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "WEB-RECEIPT-1")
        self.assertContains(response, "A4 Sheet")


class StoreProfileTests(StorefrontTestCase):
    def test_delivery_fee_and_free_threshold(self):
        self.assertEqual(self.profile.delivery_fee_for(Decimal("100.00")), Decimal("25.00"))
        self.assertEqual(self.profile.delivery_fee_for(Decimal("500.00")), Decimal("0.00"))
        self.assertEqual(
            self.profile.free_delivery_remaining(Decimal("480.00")), Decimal("20.00")
        )
        self.assertEqual(
            self.profile.free_delivery_remaining(Decimal("600.00")), Decimal("0.00")
        )

    def test_whatsapp_url_normalises_local_number(self):
        self.profile.whatsapp = "024 000 0000"
        self.assertEqual(self.profile.whatsapp_url, "https://wa.me/233240000000")

    def test_profile_falls_back_to_organization_details(self):
        self.assertEqual(self.profile.display_brand, "YADA Print Studio")
        self.assertEqual(self.profile.display_phone, "0302000000")
        self.assertEqual(self.profile.display_currency, "GHS")
