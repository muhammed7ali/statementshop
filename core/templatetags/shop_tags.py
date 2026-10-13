from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def inr(value):
    """Format as Indian rupees with lakh/crore grouping: 103800 -> ₹1,03,800."""
    try:
        d = Decimal(value).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        return ""
    sign = "-" if d < 0 else ""
    d = abs(d)
    whole = int(d)
    paise = int((d - whole) * 100)
    s = str(whole)
    head, tail = s[:-3], s[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    out = ",".join(groups + [tail]) if groups else tail
    return f"{sign}₹{out}" + (f".{paise:02d}" if paise else "")


@register.filter
def multiply(a, b):
    try:
        return Decimal(a) * Decimal(b)
    except (InvalidOperation, TypeError, ValueError):
        return ""


@register.simple_tag
def status_classes(status):
    return {
        "pending": "bg-surface-container-high text-on-surface-variant",
        "paid": "bg-secondary-container text-on-secondary-container",
        "shipped": "bg-secondary-container text-on-secondary-container",
        "delivered": "bg-secondary text-on-secondary",
        "cancelled": "bg-error-container text-on-error-container",
    }.get(status, "bg-surface-container-high text-on-surface-variant")
