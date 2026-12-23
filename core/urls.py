from django.contrib.sitemaps.views import sitemap
from django.urls import path

from . import views
from .sitemaps import CategorySitemap, CollabSitemap, ProductSitemap, StaticSitemap

app_name = "core"

sitemaps = {"static": StaticSitemap, "categories": CategorySitemap, "products": ProductSitemap, "collabs": CollabSitemap}

urlpatterns = [
    path("", views.home, name="home"),
    path("contact/", views.contact, name="contact"),
    path("privacy-policy/", views.static_page("core/privacy.html"), name="privacy"),
    path("terms-of-service/", views.static_page("core/terms.html"), name="terms"),
    path("shipping-returns/", views.static_page("core/shipping.html"), name="shipping"),
    path("robots.txt", views.robots_txt, name="robots"),
    path("sitemap.xml", sitemap, {"sitemaps": sitemaps}, name="sitemap"),
    path("healthz", views.healthz, name="healthz"),
]
