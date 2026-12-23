from django.conf import settings
from django.core.cache import cache

from catalog.models import Category
from collabs.models import Collab


def site(request):
    nav = cache.get_or_set(
        "nav_categories",
        lambda: list(Category.objects.filter(is_active=True).values("name", "slug")[:3]),
        60,
    )
    collabs = cache.get_or_set(
        "nav_collabs",
        lambda: list(Collab.objects.filter(is_active=True).values("name", "slug")[:2]),
        60,
    )
    return {
        "nav_collabs": collabs,
        "SHOP_NAME": settings.SHOP_NAME,
        "SHOP_EMAIL": settings.SHOP_EMAIL,
        "SHOP_PHONE": settings.SHOP_PHONE,
        "SHOP_ADDRESS": settings.SHOP_ADDRESS,
        "FREE_SHIPPING_THRESHOLD": settings.FREE_SHIPPING_THRESHOLD,
        "nav_categories": nav,
        "ADMIN_URL_PATH": settings.ADMIN_URL,
    }
