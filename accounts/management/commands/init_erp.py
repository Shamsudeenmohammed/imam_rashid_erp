"""Seed the initial ERP data: organization, branches, system roles, owner.

Example:
    python manage.py init_erp --owner-username owner --owner-password 's3cret' --owner-email owner@imamrashid.example
"""

from django.contrib.auth.models import Permission
from django.core.management.base import BaseCommand

from accounts.models import Role, User
from organizations.models import Branch, BranchAccess, Organization


def _perm(app_label, codename):
    return (app_label, codename)


# Default permission seeds for the system roles. Permissions created from each
# app's Model.Meta are available after ``migrate`` runs.
ROLE_PERMISSIONS = {
    "super_admin": {
        "name": "Super Administrator",
        "permissions": [
            _perm("accounts", "view_user"),
            _perm("accounts", "change_user"),
            _perm("accounts", "view_role"),
            _perm("accounts", "change_role"),
            _perm("accounts", "can_manage_users"),
            _perm("accounts", "can_manage_roles"),
            _perm("organizations", "view_organization"),
            _perm("organizations", "change_organization"),
            _perm("organizations", "view_branch"),
            _perm("organizations", "add_branch"),
            _perm("organizations", "change_branch"),
            _perm("organizations", "view_branchaccess"),
            _perm("organizations", "add_branchaccess"),
            _perm("organizations", "change_branchaccess"),
            _perm("accounts", "can_manage_organization"),
            _perm("accounts", "can_manage_branches"),
            _perm("audit", "view_auditlog"),
            _perm("audit", "can_view_audit_logs"),
            _perm("partners", "view_partner"),
            _perm("partners", "add_partner"),
            _perm("partners", "change_partner"),
            _perm("catalog", "view_category"),
            _perm("catalog", "add_category"),
            _perm("catalog", "change_category"),
            _perm("catalog", "view_product"),
            _perm("catalog", "add_product"),
            _perm("catalog", "change_product"),
            _perm("inventory", "view_warehouse"),
            _perm("inventory", "add_warehouse"),
            _perm("inventory", "change_warehouse"),
            _perm("inventory", "view_stockmovement"),
            _perm("inventory", "add_stockmovement"),
            _perm("sales", "view_quotation"),
            _perm("sales", "add_quotation"),
            _perm("sales", "change_quotation"),
            _perm("sales", "view_salesorder"),
            _perm("sales", "add_salesorder"),
            _perm("sales", "change_salesorder"),
            _perm("sales", "view_invoice"),
            _perm("sales", "add_invoice"),
            _perm("sales", "change_invoice"),
            _perm("sales", "view_payment"),
            _perm("sales", "add_payment"),
            _perm("purchasing", "view_purchaseorder"),
            _perm("purchasing", "add_purchaseorder"),
            _perm("purchasing", "change_purchaseorder"),
            _perm("purchasing", "view_goodsreceipt"),
            _perm("purchasing", "add_goodsreceipt"),
            _perm("purchasing", "change_goodsreceipt"),
            _perm("production", "view_printjob"),
            _perm("production", "add_printjob"),
            _perm("production", "change_printjob"),
            _perm("machines", "view_machine"),
            _perm("machines", "add_machine"),
            _perm("machines", "change_machine"),
            _perm("machines", "view_maintenancerecord"),
            _perm("machines", "add_maintenancerecord"),
            _perm("machines", "change_maintenancerecord"),
            _perm("finance", "view_expense"),
            _perm("finance", "add_expense"),
            _perm("finance", "change_expense"),
        ],
    },
    "general_manager": {
        "name": "General Manager",
        "permissions": [
            _perm("accounts", "view_user"),
            _perm("accounts", "view_role"),
            _perm("organizations", "view_organization"),
            _perm("organizations", "view_branch"),
            _perm("organizations", "view_branchaccess"),
            _perm("audit", "view_auditlog"),
            _perm("audit", "can_view_audit_logs"),
            _perm("partners", "view_partner"),
            _perm("partners", "add_partner"),
            _perm("partners", "change_partner"),
            _perm("catalog", "view_category"),
            _perm("catalog", "add_category"),
            _perm("catalog", "view_product"),
            _perm("catalog", "add_product"),
            _perm("catalog", "change_product"),
            _perm("inventory", "view_warehouse"),
            _perm("inventory", "add_warehouse"),
            _perm("inventory", "view_stockmovement"),
            _perm("inventory", "add_stockmovement"),
            _perm("sales", "view_quotation"),
            _perm("sales", "add_quotation"),
            _perm("sales", "change_quotation"),
            _perm("sales", "view_salesorder"),
            _perm("sales", "add_salesorder"),
            _perm("sales", "change_salesorder"),
            _perm("sales", "view_invoice"),
            _perm("sales", "add_invoice"),
            _perm("sales", "view_payment"),
            _perm("sales", "add_payment"),
            _perm("purchasing", "view_purchaseorder"),
            _perm("purchasing", "add_purchaseorder"),
            _perm("purchasing", "change_purchaseorder"),
            _perm("purchasing", "view_goodsreceipt"),
            _perm("purchasing", "add_goodsreceipt"),
            _perm("production", "view_printjob"),
            _perm("production", "add_printjob"),
            _perm("production", "change_printjob"),
            _perm("machines", "view_machine"),
            _perm("machines", "add_machine"),
            _perm("machines", "view_maintenancerecord"),
            _perm("machines", "add_maintenancerecord"),
            _perm("finance", "view_expense"),
            _perm("finance", "add_expense"),
        ],
    },
    "branch_manager": {
        "name": "Branch Manager",
        "permissions": [
            _perm("accounts", "view_user"),
            _perm("accounts", "view_role"),
            _perm("organizations", "view_organization"),
            _perm("organizations", "view_branch"),
            _perm("organizations", "view_branchaccess"),
            _perm("audit", "view_auditlog"),
            _perm("partners", "view_partner"),
            _perm("partners", "add_partner"),
            _perm("partners", "change_partner"),
            _perm("catalog", "view_product"),
            _perm("catalog", "add_product"),
            _perm("inventory", "view_warehouse"),
            _perm("inventory", "view_stockmovement"),
            _perm("inventory", "add_stockmovement"),
            _perm("sales", "view_quotation"),
            _perm("sales", "add_quotation"),
            _perm("sales", "change_quotation"),
            _perm("sales", "view_salesorder"),
            _perm("sales", "add_salesorder"),
            _perm("sales", "change_salesorder"),
            _perm("sales", "view_invoice"),
            _perm("sales", "add_invoice"),
            _perm("sales", "view_payment"),
            _perm("sales", "add_payment"),
            _perm("purchasing", "view_purchaseorder"),
            _perm("purchasing", "add_purchaseorder"),
            _perm("purchasing", "view_goodsreceipt"),
            _perm("purchasing", "add_goodsreceipt"),
            _perm("production", "view_printjob"),
            _perm("production", "add_printjob"),
            _perm("production", "change_printjob"),
            _perm("machines", "view_machine"),
            _perm("machines", "view_maintenancerecord"),
            _perm("finance", "view_expense"),
            _perm("finance", "add_expense"),
        ],
    },
    "accountant": {
        "name": "Accountant",
        "permissions": [
            _perm("organizations", "view_organization"),
            _perm("organizations", "view_branch"),
            _perm("partners", "view_partner"),
            _perm("sales", "view_quotation"),
            _perm("sales", "view_salesorder"),
            _perm("sales", "view_invoice"),
            _perm("sales", "add_invoice"),
            _perm("sales", "view_payment"),
            _perm("sales", "add_payment"),
            _perm("purchasing", "view_purchaseorder"),
            _perm("purchasing", "view_goodsreceipt"),
            _perm("finance", "view_expense"),
            _perm("finance", "add_expense"),
            _perm("finance", "change_expense"),
        ],
    },
    "sales_manager": {
        "name": "Sales Manager",
        "permissions": [
            _perm("organizations", "view_organization"),
            _perm("organizations", "view_branch"),
            _perm("partners", "view_partner"),
            _perm("partners", "add_partner"),
            _perm("partners", "change_partner"),
            _perm("catalog", "view_product"),
            _perm("sales", "view_quotation"),
            _perm("sales", "add_quotation"),
            _perm("sales", "change_quotation"),
            _perm("sales", "view_salesorder"),
            _perm("sales", "add_salesorder"),
            _perm("sales", "change_salesorder"),
            _perm("sales", "view_invoice"),
            _perm("sales", "add_invoice"),
            _perm("sales", "view_payment"),
            _perm("sales", "add_payment"),
        ],
    },
    "sales_officer": {
        "name": "Sales Officer",
        "permissions": [
            _perm("organizations", "view_organization"),
            _perm("organizations", "view_branch"),
            _perm("partners", "view_partner"),
            _perm("partners", "add_partner"),
            _perm("catalog", "view_product"),
            _perm("sales", "view_quotation"),
            _perm("sales", "add_quotation"),
            _perm("sales", "view_salesorder"),
            _perm("sales", "add_salesorder"),
            _perm("sales", "view_invoice"),
            _perm("sales", "view_payment"),
            _perm("sales", "add_payment"),
        ],
    },
    "production_manager": {
        "name": "Production Manager",
        "permissions": [
            _perm("organizations", "view_organization"),
            _perm("organizations", "view_branch"),
            _perm("catalog", "view_product"),
            _perm("catalog", "add_product"),
            _perm("inventory", "view_warehouse"),
            _perm("inventory", "view_stockmovement"),
            _perm("inventory", "add_stockmovement"),
            _perm("production", "view_printjob"),
            _perm("production", "add_printjob"),
            _perm("production", "change_printjob"),
            _perm("machines", "view_machine"),
            _perm("machines", "add_machine"),
            _perm("machines", "change_machine"),
            _perm("machines", "view_maintenancerecord"),
            _perm("machines", "add_maintenancerecord"),
            _perm("machines", "change_maintenancerecord"),
        ],
    },
    "production_operator": {
        "name": "Production Operator",
        "permissions": [
            _perm("organizations", "view_organization"),
            _perm("organizations", "view_branch"),
            _perm("catalog", "view_product"),
            _perm("production", "view_printjob"),
            _perm("production", "add_printjob"),
            _perm("production", "change_printjob"),
            _perm("machines", "view_machine"),
            _perm("machines", "view_maintenancerecord"),
            _perm("machines", "add_maintenancerecord"),
        ],
    },
    "store_manager": {
        "name": "Store Manager",
        "permissions": [
            _perm("organizations", "view_organization"),
            _perm("organizations", "view_branch"),
            _perm("partners", "view_partner"),
            _perm("catalog", "view_product"),
            _perm("catalog", "add_product"),
            _perm("inventory", "view_warehouse"),
            _perm("inventory", "add_warehouse"),
            _perm("inventory", "change_warehouse"),
            _perm("inventory", "view_stockmovement"),
            _perm("inventory", "add_stockmovement"),
            _perm("purchasing", "view_purchaseorder"),
            _perm("purchasing", "add_purchaseorder"),
            _perm("purchasing", "view_goodsreceipt"),
            _perm("purchasing", "add_goodsreceipt"),
            _perm("purchasing", "change_goodsreceipt"),
        ],
    },
    "storekeeper": {
        "name": "Storekeeper",
        "permissions": [
            _perm("organizations", "view_organization"),
            _perm("organizations", "view_branch"),
            _perm("catalog", "view_product"),
            _perm("inventory", "view_warehouse"),
            _perm("inventory", "view_stockmovement"),
            _perm("inventory", "add_stockmovement"),
            _perm("purchasing", "view_purchaseorder"),
            _perm("purchasing", "view_goodsreceipt"),
            _perm("purchasing", "add_goodsreceipt"),
        ],
    },
    "machine_operator": {
        "name": "Machine Operator",
        "permissions": [
            _perm("organizations", "view_organization"),
            _perm("organizations", "view_branch"),
            _perm("machines", "view_machine"),
            _perm("production", "view_printjob"),
            _perm("production", "change_printjob"),
            _perm("machines", "view_maintenancerecord"),
        ],
    },
    "cashier": {
        "name": "Cashier",
        "permissions": [
            _perm("organizations", "view_organization"),
            _perm("partners", "view_partner"),
            _perm("sales", "view_invoice"),
            _perm("sales", "add_payment"),
        ],
    },
    "delivery_officer": {
        "name": "Delivery Officer",
        "permissions": [
            _perm("organizations", "view_organization"),
            _perm("organizations", "view_branch"),
            _perm("partners", "view_partner"),
            _perm("sales", "view_salesorder"),
            _perm("sales", "view_delivery"),
        ],
    },
    "auditor": {
        "name": "Auditor",
        "permissions": [
            _perm("audit", "view_auditlog"),
            _perm("audit", "can_view_audit_logs"),
            _perm("organizations", "view_organization"),
            _perm("organizations", "view_branch"),
            _perm("accounts", "view_user"),
            _perm("partners", "view_partner"),
            _perm("catalog", "view_product"),
            _perm("inventory", "view_stockmovement"),
            _perm("sales", "view_quotation"),
            _perm("sales", "view_salesorder"),
            _perm("sales", "view_invoice"),
            _perm("sales", "view_payment"),
            _perm("purchasing", "view_purchaseorder"),
            _perm("purchasing", "view_goodsreceipt"),
            _perm("production", "view_printjob"),
            _perm("machines", "view_machine"),
            _perm("machines", "view_maintenancerecord"),
            _perm("finance", "view_expense"),
        ],
    },
}


class Command(BaseCommand):
    help = "Seed the initial YADA TECH X SMT ERP data."

    def add_arguments(self, parser):
        parser.add_argument("--owner-username", default=None)
        parser.add_argument("--owner-password", default=None)
        parser.add_argument("--owner-email", default="")
        parser.add_argument(
            "--reset-permissions",
            action="store_true",
            help="Re-apply the default permission sets to existing system roles.",
        )
        parser.add_argument(
            "--no-default-branch",
            action="store_true",
            help="Do not create the default Northern branch.",
        )

    def handle(self, *args, **options):
        org, created = Organization.objects.get_or_create(
            name="YADA TECH X SMT",
            defaults={
                "currency": "GHS",
                "registration_number": "",
                "is_active": True,
            },
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"{'Created' if created else 'Found'} organization: {org} (currency {org.currency})"
            )
        )

        branch = None
        if not options["no_default_branch"]:
            branch, b_created = Branch.objects.get_or_create(
                organization=org,
                code="NOR-01",
                defaults={
                    "name": "Northern Branch",
                    "address": "",
                    "phone": "",
                    "is_active": True,
                },
            )
            self.stdout.write(
                self.style.SUCCESS(
                    f"{'Created' if b_created else 'Found'} branch: {branch}"
                )
            )

        self._seed_roles(options["reset_permissions"])

        if options["owner_username"]:
            self._seed_owner(org, branch, options)

        self.stdout.write(self.style.SUCCESS("Done. You can now create a superuser with: python manage.py createsuperuser"))
        self.stdout.write(
            self.style.WARNING("Next: log in and assign users to branches under Users -> Role access.")
        )

    def _seed_roles(self, reset):
        created_count = 0
        for code, spec in ROLE_PERMISSIONS.items():
            role, created = Role.objects.get_or_create(
                code=code,
                defaults={
                    "name": spec["name"],
                    "is_system": True,
                    "is_active": True,
                    "description": f"System role: {spec['name']}.",
                },
            )
            if created:
                created_count += 1
                self.stdout.write(f"  role created: {role.name}")
            if reset or created:
                role.permissions.set(self._lookup_permissions(spec["permissions"]))
                current = set(
                    role.permissions.values_list("content_type__app_label", "codename")
                )
                missing = set(spec["permissions"]) - current
                if missing:
                    self.stdout.write(
                        self.style.WARNING(
                            f"  {len(missing)} permissions could not be seeded for {role.name}: {sorted(missing)}"
                        )
                    )
        self.stdout.write(f"Roles: {created_count} created, {len(ROLE_PERMISSIONS)} total.")

    def _lookup_permissions(self, pairs):
        perms = []
        for app_label, codename in pairs:
            qs = Permission.objects.filter(codename=codename, content_type__app_label=app_label)
            if qs.exists():
                perms.append(qs.first())
        return perms

    def _seed_owner(self, org, branch, options):
        username = options["owner_username"]
        password = options["owner_password"]
        user = User.objects.filter(username=username).first()
        if user is None:
            user = User(username=username, email=options["owner_email"])
            user.set_password(password)
            user.is_superuser = True
            user.is_account_owner = True
            user.is_staff = True
            user.organization = org
            user.save()
            self.stdout.write(self.style.SUCCESS(f"Owner account created: {username}"))
        else:
            self.stdout.write(self.style.WARNING(f"Owner account already exists: {username}"))

        if branch is not None:
            BranchAccess.objects.get_or_create(
                user=user,
                branch=branch,
                defaults={"is_primary": True, "is_active": True},
            )