from decimal import Decimal

from django.conf import settings


def shipping_for(subtotal):
    """Flat rate under the free-shipping threshold; free above it (all in INR)."""
    subtotal = Decimal(subtotal)
    if subtotal <= 0 or subtotal >= settings.FREE_SHIPPING_THRESHOLD:
        return Decimal("0")
    return Decimal(settings.SHIPPING_FLAT_RATE)


def totals(subtotal):
    subtotal = Decimal(subtotal)
    shipping = shipping_for(subtotal)
    return subtotal, shipping, subtotal + shipping
