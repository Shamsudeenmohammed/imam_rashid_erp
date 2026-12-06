from django.db.models.deletion import ProtectedError
from django.test import RequestFactory, TestCase

from accounts.models import Role, User

from .forms import BranchAccessForm, BranchForm
from .models import Branch, BranchAccess, Organization
from .services import enforce_single_primary


class DeleteGuardTests(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="Org", currency="GHS")
        self.branch = Branch.objects.create(organization=self.org, name="B", code="B-1")

    def test_organization_delete_is_protected(self):
        with self.assertRaises(ProtectedError):
            self.org.delete()
        self.assertTrue(Organization.objects.filter(pk=self.org.pk).exists())

    def test_branch_delete_is_protected(self):
        with self.assertRaises(ProtectedError):
            self.branch.delete()
        self.assertTrue(Branch.objects.filter(pk=self.branch.pk).exists())

    def test_organization_has_tax_rate_range_constraint(self):
        constraint = next(
            c
            for c in Organization._meta.constraints
            if c.name == "org_default_tax_rate_range"
        )
        self.assertIsNotNone(constraint.condition)


class PrimaryBranchServiceTests(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="Org", currency="GHS")
        self.branch_a = Branch.objects.create(organization=self.org, name="A", code="A-1")
        self.branch_b = Branch.objects.create(organization=self.org, name="B", code="B-1")
        self.user = User.objects.create_user(username="u", password="x", organization=self.org)

    def test_single_primary_is_enforced(self):
        first = BranchAccess.objects.create(user=self.user, branch=self.branch_a, is_primary=True)
        second = BranchAccess.objects.create(user=self.user, branch=self.branch_b, is_primary=False)
        # Simulate the user promoting the second access to primary.
        second.is_primary = True
        enforce_single_primary(second)
        second.save(update_fields=["is_primary"])
        first.refresh_from_db()
        self.assertTrue(second.is_primary)
        self.assertFalse(first.is_primary)

    def test_non_primary_does_not_touch_others(self):
        first = BranchAccess.objects.create(user=self.user, branch=self.branch_a, is_primary=True)
        second = BranchAccess.objects.create(user=self.user, branch=self.branch_b, is_primary=False)
        enforce_single_primary(second)
        first.refresh_from_db()
        self.assertTrue(first.is_primary)


class BranchAccessFormBranchScopingTests(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="Org", currency="GHS")
        self.branch_a = Branch.objects.create(organization=self.org, name="A", code="A-1")
        self.branch_b = Branch.objects.create(organization=self.org, name="B", code="B-1")
        self.user = User.objects.create_user(username="u", password="x", organization=self.org)
        BranchAccess.objects.create(user=self.user, branch=self.branch_a)

    def _request_for(self, user):
        request = RequestFactory().get("/")
        request.user = user
        return request

    def test_non_superuser_sees_only_accessible_branches(self):
        form = BranchAccessForm(request=self._request_for(self.user))
        branch_choices = {b.pk for b in form.fields["branch"].queryset}
        self.assertIn(self.branch_a.pk, branch_choices)
        self.assertNotIn(self.branch_b.pk, branch_choices)

    def test_superuser_sees_all_active_branches(self):
        owner = User.objects.create_user(
            username="owner", password="x", organization=self.org, is_superuser=True
        )
        form = BranchAccessForm(request=self._request_for(owner))
        branch_choices = {b.pk for b in form.fields["branch"].queryset}
        self.assertIn(self.branch_a.pk, branch_choices)
        self.assertIn(self.branch_b.pk, branch_choices)


class BranchFormManagerValidationTests(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="Org", currency="GHS")
        self.other_org = Organization.objects.create(name="Other", currency="GHS")

    def test_manager_must_belong_to_the_same_organization(self):
        manager = User.objects.create_user(
            username="m", password="x", organization=self.other_org
        )
        form = BranchForm(
            request=None,
            data={
                "organization": self.org.pk,
                "name": "A",
                "code": "A-1",
                "manager": manager.pk,
                "is_active": "on",
            },
        )
        self.assertFalse(form.is_valid())
        self.assertIn("manager", form.errors)

    def test_manager_from_same_organization_is_valid(self):
        manager = User.objects.create_user(
            username="m", password="x", organization=self.org
        )
        form = BranchForm(
            request=None,
            data={
                "organization": self.org.pk,
                "name": "A",
                "code": "A-1",
                "manager": manager.pk,
                "is_active": "on",
            },
        )
        self.assertTrue(form.is_valid())