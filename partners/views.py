from core.views import ERPCreateView, ERPDetailView, ERPListView, ERPUpdateView

from .forms import PartnerForm
from .models import Partner

__all__ = [
    "PartnerListView",
    "PartnerCreateView",
    "PartnerDetailView",
    "PartnerUpdateView",
]


class PartnerListView(ERPListView):
    model = Partner
    template_name = "erp/list.html"
    paginate_by = 20
    permission_required = "partners.view_partner"
    section = "partners"
    search_fields = ("name", "code", "phone", "email", "contact_person")
    columns = [
        {"label": "Name", "key": "name"},
        {"label": "Type", "key": "kind_label", "badge": True},
        {"label": "Code", "key": "code"},
        {"label": "Phone", "key": "phone"},
        {"label": "Email", "key": "email"},
        {"label": "Credit limit", "key": "credit_limit", "money": True},
    ]
    add_url_name = "partners:partner_create"


class PartnerCreateView(ERPCreateView):
    model = Partner
    template_name = "erp/form.html"
    form_class = PartnerForm
    form_has_request = True
    permission_required = "partners.add_partner"
    section = "partners"
    audit_model = "partners.Partner"
    success_url_name = "partners:partner_detail"
    page_title = "Add partner"


class PartnerDetailView(ERPDetailView):
    model = Partner
    template_name = "partners/partner_detail.html"
    context_object_name = "partner"
    permission_required = "partners.view_partner"
    section = "partners"
    detail_fields = [
        ("Type", "kind_label"),
        ("Code", "code"),
        ("Home branch", "branch.name"),
        ("Contact person", "contact_person"),
        ("Phone", "phone"),
        ("Email", "email"),
        ("Address", "address"),
        ("Tax / TIN", "tax_id"),
        ("Credit limit", "credit_limit"),
        ("Active", "is_active"),
    ]


class PartnerUpdateView(ERPUpdateView):
    model = Partner
    template_name = "erp/form.html"
    form_class = PartnerForm
    form_has_request = True
    permission_required = "partners.change_partner"
    section = "partners"
    audit_model = "partners.Partner"
    success_url_name = "partners:partner_detail"
    page_title = "Edit partner"