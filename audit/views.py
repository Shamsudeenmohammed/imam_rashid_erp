from django.views.generic import ListView

from core.mixins import PermRequiredMixin

from .models import AuditLog

__all__ = ["AuditLogListView"]


class AuditLogListView(PermRequiredMixin, ListView):
    template_name = "audit/audit_log_list.html"
    context_object_name = "entries"
    paginate_by = 25
    permission_required = "audit.can_view_audit_logs"

    def get_queryset(self):
        qs = (
            AuditLog.objects.select_related("user", "branch", "organization")
            .order_by("-created_at")
        )
        action = self.request.GET.get("action", "").strip()
        q = self.request.GET.get("q", "").strip()
        if action:
            qs = qs.filter(action=action)
        if q:
            qs = qs.filter(object_repr__icontains=q)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["actions"] = AuditLog.actions()
        context["current_action"] = self.request.GET.get("action", "")
        context["q"] = self.request.GET.get("q", "")
        return context