from organizations.access import user_branches
from organizations.models import Organization

__all__ = ["erp_context"]


def erp_context(request):
    """Global template context: active organization, accessible branches and
    the user's active branch selection."""
    if not request.user.is_authenticated:
        return {"erp_organization": None, "user_branches": [], "current_branch": None}

    organization = Organization.objects.filter(is_active=True).first()
    branches = list(user_branches(request.user))
    current_branch = None
    current_id = request.session.get("current_branch_id")
    if current_id:
        current_branch = next((b for b in branches if b.pk == current_id), None)
    if current_branch is None and hasattr(request.user, "primary_branch"):
        current_branch = request.user.primary_branch.branch if request.user.primary_branch else None
        if current_branch is not None and current_branch not in branches:
            current_branch = None
    if current_branch is None and branches:
        # A single authorized branch is the obvious default; multiple branches
        # keep the explicit selector in the topbar.
        current_branch = branches[0]

    url_name = getattr(request.resolver_match, "url_name", "") or ""
    app_name = getattr(request.resolver_match, "app_name", "") or ""
    section = "dashboard"

    if url_name in (
        "org_detail",
        "org_update",
        "branch_list",
        "branch_detail",
        "branch_create",
        "branch_update",
        "branch_access_add",
        "branch_access_update",
        "branch_access_toggle",
    ):
        section = "organization"
    elif url_name.startswith(("user_", "role_")):
        section = "accounts"
    elif url_name == "audit_log_list":
        section = "audit"
    elif app_name == "partners":
        section = "partners"
    elif app_name == "catalog":
        section = "catalog"
    elif app_name == "inventory":
        section = "inventory"
    elif app_name == "sales":
        section = "sales"
    elif app_name == "purchasing":
        section = "purchasing"
    elif app_name == "production":
        section = "production"
    elif app_name == "machines":
        section = "machines"
    elif app_name == "finance":
        section = "finance"

    return {
        "erp_organization": organization,
        "user_branches": branches,
        "current_branch": current_branch,
        "section": section,
    }