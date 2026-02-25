"""
Configuração de URLs raiz do projeto ERP Solar.
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("users/", include("apps.users.urls")),
    path("crm/", include("apps.crm.urls")),
    path("catalogo/", include("apps.catalog.urls")),
    path("vendas/", include("apps.sales.urls")),
    path("faturamento/", include("apps.billing.urls")),
    path("instalacao/", include("apps.installation.urls")),
    path("estoque/", include("apps.inventory.urls")),
    path("", include("apps.core.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
