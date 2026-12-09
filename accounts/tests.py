from django.contrib.auth.models import Permission
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.urls import reverse

from audit.models import AuditLog
from organizations.models import Branch, BranchAccess, Organization

from .models import Role, User


class RoleDeleteGuardTests(TestCase):
    def test_role_delete_is_protected(self):
        role = Role.objects.create(name="Custom", code="custom_r", is_system=False)
        with self.assertRaises(ProtectedError):
            role.delete()
        self.assertTrue(Role.objects.filter(pk=role.pk).exists())


class UserDeleteGuardTests(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="Test Org", currency="GHS")

    def test_owner_cannot_be_deleted(self):
        owner = User.objects.create_user(
            username="owner", password="x", organization=self.org, is_account_owner=True
        )
        with self.assertRaises(ProtectedError):
            owner.delete()

    def test_user_with_audit_log_cannot_be_deleted(self):
        user = User.objects.create_user(username="hist", password="x", organization=self.org)
        AuditLog.objects.create(user=user, action="login", model="accounts.User", object_repr="hist")
        with self.assertRaises(ProtectedError):
            user.delete()

    def test_user_with_branch_access_cannot_be_deleted(self):
        user = User.objects.create_user(username="staff", password="x", organization=self.org)
        branch = Branch.objects.create(organization=self.org, name="B", code="B-1")
        BranchAccess.objects.create(user=user, branch=branch, is_primary=True)
        with self.assertRaises(ProtectedError):
            user.delete()

    def test_clean_user_can_be_deleted(self):
        user = User.objects.create_user(username="temp", password="x")
        user.delete()
        self.assertFalse(User.objects.filter(username="temp").exists())


class RoleBackendTests(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="Org", currency="GHS")
        self.branch = Branch.objects.create(organization=self.org, name="A", code="A-1")
        self.user = User.objects.create_user(username="u1", password="x", organization=self.org)
        self.role = Role.objects.create(name="NR", code="n_r")
        self.view_perm = Permission.objects.get(
            codename="view_user", content_type__app_label="accounts"
        )
        self.role.permissions.add(self.view_perm)
        self.access = BranchAccess.objects.create(user=self.user, branch=self.branch)

    def test_role_permission_granted_via_branch_access(self):
        self.access.roles.add(self.role)
        self.assertTrue(self.user.has_perm("accounts.view_user"))

    def test_revoked_access_withdraws_permission(self):
        self.access.roles.add(self.role)
        self.assertTrue(self.user.has_perm("accounts.view_user"))
        self.access.is_active = False
        self.access.save(update_fields=["is_active", "updated_at"])
        fresh = User.objects.get(pk=self.user.pk)
        self.assertFalse(fresh.has_perm("accounts.view_user"))

    def test_user_without_role_has_no_permission(self):
        self.assertFalse(self.user.has_perm("accounts.view_user"))


class ViewSmokeTests(TestCase):
    """Core pages must render for a superuser without erroring."""

    def setUp(self):
        self.org = Organization.objects.create(name="Smoke Org", currency="GHS")
        self.superuser = User.objects.create_superuser(username="root", password="x")
        self.client.force_login(self.superuser)

    def test_dashboard_renders(self):
        response = self.client.get(reverse("accounts:dashboard"))
        self.assertEqual(response.status_code, 200)

    def test_user_and_role_pages_render(self):
        for name in ("accounts:user_list", "accounts:role_list"):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 200)

    def test_audit_log_page_renders(self):
        response = self.client.get(reverse("audit_log_list"))
        self.assertEqual(response.status_code, 200)

    def test_organization_and_branch_pages_render(self):
        for name in (
            "organizations:org_detail",
            "organizations:branch_list",
        ):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 200)


class DjangoAdminThemeTests(TestCase):
    """Django backend dashboard is professionally themed (Jazzmin) + staff-only links."""

    def setUp(self):
        self.org = Organization.objects.create(name="Org", currency="GHS")
        self.staff = User.objects.create_user(
            username="staff", password="x", organization=self.org, is_staff=True
        )
        self.regular = User.objects.create_user(
            username="regular", password="x", organization=self.org, is_staff=False
        )

    def test_admin_uses_jazzmin_theme_and_branding(self):
        from django.conf import settings

        # Jazzmin is enabled and must precede django.contrib.admin.
        self.assertIn("jazzmin", settings.INSTALLED_APPS)
        self.assertLess(
            settings.INSTALLED_APPS.index("jazzmin"),
            settings.INSTALLED_APPS.index("django.contrib.admin"),
        )
        self.assertEqual(settings.JAZZMIN_SETTINGS["site_header"], "YADA TECH X SMT Backend")
        self.assertEqual(settings.JAZZMIN_SETTINGS["site_title"], "YADA TECH X SMT Admin")
        self.assertEqual(settings.JAZZMIN_SETTINGS["custom_css"], "css/admin-jazzmin.css")

        self.client.force_login(self.staff)
        response = self.client.get(reverse("admin:index"))
        self.assertEqual(response.status_code, 200)
        # Filenames are hashed by manifest storage in production, so match the
        # stable part of each asset path rather than the unhashed filename.
        self.assertContains(response, "vendor/adminlte/css/adminlte.min")  # AdminLTE framework
        self.assertContains(response, "css/admin-jazzmin.")  # custom layer
        self.assertContains(response, "YADA TECH X SMT Backend")

    def test_jazzmin_custom_features_enabled(self):
        from django.conf import settings

        s = settings.JAZZMIN_SETTINGS
        self.assertTrue(s["related_modal_active"])
        self.assertTrue(s["topmenu_links"])
        self.assertTrue(s["usermenu_links"])
        self.assertTrue(s["custom_links"])
        self.assertTrue(s["icons"])
        self.assertTrue(s["search_model"])
        self.assertTrue(settings.JAZZMIN_UI_TWEAKS)

        self.client.force_login(self.staff)
        response = self.client.get(reverse("admin:index"))
        # Custom top-menu + sidebar links render.
        self.assertContains(response, "Online store")
        self.assertContains(response, "ERP dashboard")

    def test_django_admin_requires_staff_access(self):
        # Anonymous users are redirected to login.
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 302)
        # Authenticated non-staff users are also denied.
        self.client.force_login(self.regular)
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 302)

    def test_admin_link_on_erp_dashboard_for_staff_only(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("accounts:dashboard"))
        self.assertContains(response, reverse("admin:index"))

        self.client.force_login(self.regular)
        response = self.client.get(reverse("accounts:dashboard"))
        self.assertNotContains(response, reverse("admin:index"))