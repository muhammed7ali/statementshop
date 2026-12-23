from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from catalog.models import Category, Product
from collabs.models import Collab


class StaticSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.6

    def items(self):
        return ["core:home", "catalog:list", "core:contact"]

    def location(self, item):
        return reverse(item)


class CategorySitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.7

    def items(self):
        return Category.objects.filter(is_active=True)


class ProductSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.8

    def items(self):
        return Product.objects.filter(is_active=True, category__is_active=True)

    def lastmod(self, obj):
        return obj.updated_at


class CollabSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.7

    def items(self):
        return Collab.objects.filter(is_active=True)
