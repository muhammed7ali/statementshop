from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "STATEMND Administration"
admin.site.site_title = "STATEMND Admin"
admin.site.index_title = "Database administration"

urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    path("account/", include("accounts.urls")),
    path("shop/", include("catalog.urls")),
    path("cart/", include("cart.urls")),
    path("collab/", include("collabs.urls")),
    path("dashboard/", include("dashboard.urls")),
    path("", include("orders.urls")),
    path("", include("core.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler404 = "core.views.not_found"
handler500 = "core.views.server_error"
