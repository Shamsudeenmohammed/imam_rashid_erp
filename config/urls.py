from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("django.contrib.auth.urls")),
    # Public storefront at the root. The ERP dashboard lives at /dashboard/.
    path("", include("storefront.urls")),
    path("dashboard/", include("accounts.urls")),
    path("organization/", include("organizations.urls")),
    path("audit/", include("audit.urls")),
    path("partners/", include("partners.urls")),
    path("catalog/", include("catalog.urls")),
    path("inventory/", include("inventory.urls")),
    path("sales/", include("sales.urls")),
    path("purchasing/", include("purchasing.urls")),
    path("production/", include("production.urls")),
    path("machines/", include("machines.urls")),
    path("finance/", include("finance.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)