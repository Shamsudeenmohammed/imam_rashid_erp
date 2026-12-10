"""Customer registration, order history, profile and order-linking tests."""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from catalog.models import Category, Product
from organizations.models import Organization
from storefront.models import NewsletterSubscriber, OnlineOrder, OnlineOrderItem

User = get_user_model()

PASSWORD = "Correct-Horse-Battery-Staple-42"


class CustomerAccountTests(TestCase):
    def create_customer(self, email="ama@example.com", password=PASSWORD):
        user = User.objects.create_user(
            username=f"customer-{email.replace('@', '-').replace('.', '-')}",
            email=email,
            password=password,
            first_name="Ama",
            last_name="Mensah",
            phone="0240000000",
            account_type=User.AccountType.CUSTOMER,
        )
        return user

    def make_order(self, user=None, *, reference="WEB-ACCOUNT-0001", email=None, **extra):
        values = {
            "reference": reference,
            "customer": user,
            "customer_name": "Ama Mensah",
            "email": email or (user.email if user else "guest@example.com"),
            "phone": "0240000000",
            "delivery_method": "PICKUP",
            "subtotal": Decimal("50.00"),
            "delivery_fee": Decimal("0.00"),
            "total": Decimal("50.00"),
            "status": "PAID",
            "fulfilment_status": "PROCESSING",
        }
        values.update(extra)
        return OnlineOrder.objects.create(**values)

    # -- registration & authentication ----------------------------------
    def test_customer_can_sign_up_log_in_and_log_out(self):
        response = self.client.post(
            reverse("storefront:account_signup"),
            {
                "full_name": "Ama Mensah",
                "email": "Ama@Example.com",
                "phone": "0240000000",
                "password1": PASSWORD,
                "password2": PASSWORD,
                "marketing_opt_in": "on",
                "website": "",
            },
        )

        self.assertRedirects(response, reverse("storefront:account_home"))
        user = User.objects.get(email="ama@example.com")
        self.assertEqual(user.account_type, User.AccountType.CUSTOMER)
        self.assertTrue(user.is_customer)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertEqual(user.first_name, "Ama")
        self.assertEqual(user.last_name, "Mensah")
        self.assertTrue(user.marketing_opt_in)
        self.assertEqual(user.username[:9], "customer-")
        self.assertTrue(user.check_password(PASSWORD))
        self.assertTrue(NewsletterSubscriber.objects.filter(email="ama@example.com").exists())

        response = self.client.get(reverse("storefront:account_home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ama Mensah")

        self.client.post(reverse("storefront:account_logout"))
        response = self.client.get(reverse("storefront:account_home"))
        self.assertRedirects(
            response,
            f"{reverse('storefront:account_login')}?next={reverse('storefront:account_home')}",
            fetch_redirect_response=False,
        )

        response = self.client.post(
            reverse("storefront:account_login"),
            {"username": "AMA@example.com", "password": PASSWORD},
        )
        self.assertRedirects(response, reverse("storefront:account_home"))

    def test_duplicate_email_is_rejected_and_next_is_preserved(self):
        self.create_customer(email="ama@example.com")
        next_url = reverse("storefront:checkout")
        response = self.client.post(
            reverse("storefront:account_signup") + f"?next={next_url}",
            {
                "full_name": "Ama Mensah",
                "email": "ama@example.com",
                "phone": "0240000000",
                "password1": PASSWORD,
                "password2": PASSWORD,
                "website": "",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already exists")
        self.assertEqual(User.objects.filter(email__iexact="ama@example.com").count(), 1)

    def test_safe_next_is_honoured_and_external_next_is_rejected(self):
        payload = {
            "full_name": "Ama Mensah",
            "email": "ama@example.com",
            "phone": "0240000000",
            "password1": PASSWORD,
            "password2": PASSWORD,
            "website": "",
        }
        response = self.client.post(
            reverse("storefront:account_signup"),
            {**payload, "next": reverse("storefront:checkout")},
        )
        self.assertRedirects(
            response, reverse("storefront:checkout"), fetch_redirect_response=False
        )

        self.client.logout()
        user = User.objects.get(email="ama@example.com")
        user.set_password(PASSWORD)
        user.save()
        response = self.client.post(
            reverse("storefront:account_login"),
            {
                "username": user.email,
                "password": PASSWORD,
                "next": "https://evil.example.com/steal",
            },
        )
        self.assertRedirects(response, reverse("storefront:account_home"))

    def test_customer_dashboard_redirects_erp_to_customer_account(self):
        user = self.create_customer()
        self.client.force_login(user)
        response = self.client.get(reverse("accounts:dashboard"))
        self.assertRedirects(response, reverse("storefront:account_home"))

    def test_staff_login_created_users_keep_account_type_staff(self):
        user = User.objects.create_user(
            username="staff", email="staff@example.com", password=PASSWORD
        )
        self.assertEqual(user.account_type, User.AccountType.STAFF)
        self.assertFalse(user.is_customer)

    # -- order history ---------------------------------------------------
    def test_order_history_is_scoped_to_current_customer(self):
        user = self.create_customer()
        other = self.create_customer(email="other@example.com")
        self.make_order(user, reference="WEB-OWNED-0001")
        self.make_order(other, reference="WEB-OTHER-0001")

        self.client.force_login(user)
        response = self.client.get(reverse("storefront:account_orders"))
        self.assertContains(response, "WEB-OWNED-0001")
        self.assertNotContains(response, "WEB-OTHER-0001")

        response = self.client.get(
            reverse("storefront:account_order_detail", args=["WEB-OTHER-0001"])
        )
        self.assertEqual(response.status_code, 404)

        response = self.client.get(
            reverse("storefront:account_order_detail", args=["WEB-OWNED-0001"])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "WEB-OWNED-0001")
        self.assertContains(response, "Back to my orders")

    def test_order_history_filters_and_home_summary(self):
        user = self.create_customer()
        self.make_order(user, reference="WEB-PAID-0001", status="PAID")
        self.make_order(user, reference="WEB-PEND-0001", status="PENDING")

        self.client.force_login(user)
        response = self.client.get(reverse("storefront:account_orders"), {"status": "PAID"})
        self.assertContains(response, "WEB-PAID-0001")
        self.assertNotContains(response, "WEB-PEND-0001")

        response = self.client.get(reverse("storefront:account_orders"), {"q": "WEB-PEND"})
        self.assertContains(response, "WEB-PEND-0001")
        self.assertNotContains(response, "WEB-PAID-0001")

        response = self.client.get(reverse("storefront:account_home"))
        self.assertEqual(response.context["order_count"], 2)
        self.assertEqual(response.context["paid_count"], 1)
        self.assertEqual(response.context["pending_count"], 1)

    def test_home_recent_orders_render_items_and_totals(self):
        user = self.create_customer()
        order = self.make_order(user, reference="WEB-ITEMS-0001", total=Decimal("75.00"))
        OnlineOrderItem.objects.create(
            order=order,
            name="Laptop",
            sku="LAP-001",
            quantity=1,
            unit_price=Decimal("75.00"),
        )

        self.client.force_login(user)
        response = self.client.get(reverse("storefront:account_home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Laptop")
        self.assertContains(response, "1 item")

    # -- claiming past guest orders --------------------------------------
    def test_customer_can_claim_only_unclaimed_orders_matching_their_email(self):
        user = self.create_customer(email="ama@example.com")
        mine = self.make_order(reference="WEB-GUEST-0001", email="ama@example.com")
        theirs = self.make_order(reference="WEB-GUEST-0002", email="other@example.com")
        owned = self.make_order(
            self.create_customer(email="owned@example.com"),
            reference="WEB-GUEST-0003",
            email="ama@example.com",
        )

        self.client.force_login(user)
        response = self.client.get(reverse("storefront:account_orders"))
        self.assertContains(response, "Link a past order")

        response = self.client.post(
            reverse("storefront:account_order_claim"),
            {"reference": "WEB-GUEST-0001"},
        )
        self.assertRedirects(
            response,
            reverse("storefront:account_order_detail", args=[mine.reference]),
        )
        mine.refresh_from_db()
        self.assertEqual(mine.customer, user)

        response = self.client.post(
            reverse("storefront:account_order_claim"),
            {"reference": theirs.reference},
        )
        theirs.refresh_from_db()
        self.assertIsNone(theirs.customer)

        response = self.client.post(
            reverse("storefront:account_order_claim"),
            {"reference": owned.reference},
        )
        owned.refresh_from_db()
        self.assertNotEqual(owned.customer, user)

    # -- profile ----------------------------------------------------------
    def test_customer_can_update_profile_and_marketing(self):
        user = self.create_customer()
        self.client.force_login(user)
        response = self.client.post(
            reverse("storefront:account_profile"),
            {
                "first_name": "Ama",
                "last_name": "Mensah",
                "phone": "0241111111",
                "default_address": "12 Station Road",
                "default_city": "Northern",
                "marketing_opt_in": "on",
            },
        )
        self.assertRedirects(response, reverse("storefront:account_profile"))
        user.refresh_from_db()
        self.assertEqual(user.phone, "0241111111")
        self.assertEqual(user.default_address, "12 Station Road")
        self.assertEqual(user.default_city, "Northern")
        self.assertTrue(user.marketing_opt_in)
        self.assertTrue(NewsletterSubscriber.objects.filter(email=user.email, is_active=True).exists())

        response = self.client.post(
            reverse("storefront:account_profile"),
            {
                "first_name": "Ama",
                "last_name": "Mensah",
                "phone": "0241111111",
                "default_address": "",
                "default_city": "",
                # marketing_opt_in intentionally unchecked
            },
        )
        user.refresh_from_db()
        self.assertFalse(user.marketing_opt_in)
        self.assertFalse(NewsletterSubscriber.objects.filter(email=user.email, is_active=True).exists())

    def test_customer_can_change_password(self):
        user = self.create_customer()
        self.client.force_login(user)
        new_password = "Brand-New-Secure-Pass-99!"
        response = self.client.post(
            reverse("storefront:account_password_change"),
            {
                "old_password": PASSWORD,
                "new_password1": new_password,
                "new_password2": new_password,
            },
        )
        self.assertRedirects(response, reverse("storefront:account_profile"))
        user.refresh_from_db()
        self.assertTrue(user.check_password(new_password))
        self.assertEqual(self.client.get(reverse("storefront:account_home")).status_code, 200)


class CheckoutCustomerLinkingTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(
            name="Account Store", currency="GHS", email="store@example.com"
        )
        category = Category.objects.create(organization=self.organization, name="Hardware")
        self.product = Product.objects.create(
            organization=self.organization,
            category=category,
            name="Laptop",
            code="LAP-001",
            description="A reliable laptop.",
            unit="pcs",
            cost_price=Decimal("100.00"),
            selling_price=Decimal("200.00"),
            is_active=True,
            show_in_store=True,
        )

    def test_checkout_prefill_and_customer_linking(self):
        user = User.objects.create_user(
            username="customer-checkout",
            email="ama@example.com",
            password=PASSWORD,
            first_name="Ama",
            last_name="Mensah",
            phone="0240000000",
            default_address="12 Station Road",
            default_city="Northern",
            account_type=User.AccountType.CUSTOMER,
        )
        self.client.force_login(user)

        response = self.client.post(
            reverse("storefront:cart_add", args=[self.product.pk]), {"quantity": 1}
        )
        self.assertEqual(response.status_code, 302)

        response = self.client.get(reverse("storefront:checkout"))
        self.assertEqual(response.status_code, 200)
        form = response.context["form"]
        self.assertEqual(form.initial["customer_name"], "Ama Mensah")
        self.assertEqual(form.initial["email"], "ama@example.com")
        self.assertEqual(form.initial["phone"], "0240000000")
        self.assertEqual(form.initial["address"], "12 Station Road")
        self.assertEqual(form.initial["city"], "Northern")

        response = self.client.post(
            reverse("storefront:checkout"),
            {
                "customer_name": "Ama Mensah",
                "email": "ama@example.com",
                "phone": "0240000000",
                "delivery_method": "PICKUP",
                "address": "",
                "city": "",
                "notes": "",
                "website": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        order = OnlineOrder.objects.get(customer=user)
        self.assertEqual(order.email, "ama@example.com")

    def test_guest_checkout_still_works_without_customer(self):
        self.client.post(
            reverse("storefront:cart_add", args=[self.product.pk]), {"quantity": 1}
        )
        response = self.client.post(
            reverse("storefront:checkout"),
            {
                "customer_name": "Guest Buyer",
                "email": "guest@example.com",
                "phone": "0240000000",
                "delivery_method": "PICKUP",
                "address": "",
                "city": "",
                "notes": "",
                "website": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        order = OnlineOrder.objects.get(email="guest@example.com")
        self.assertIsNone(order.customer)
