from django.conf import settings
from django.core.cache import cache

from catalog.models import Category


def site(request):
    nav = cache.get_or_set(
        "nav_categories",
        lambda: list(Category.objects.filter(is_active=True).values("name", "slug")[:3]),
        60,
    )
    return {
        "SHOP_NAME": settings.SHOP_NAME,
        "SHOP_EMAIL": settings.SHOP_EMAIL,
        "SHOP_PHONE": settings.SHOP_PHONE,
        "SHOP_ADDRESS": settings.SHOP_ADDRESS,
        "FREE_SHIPPING_THRESHOLD": settings.FREE_SHIPPING_THRESHOLD,
        "nav_categories": nav,
        "ADMIN_URL_PATH": settings.ADMIN_URL,
    }
