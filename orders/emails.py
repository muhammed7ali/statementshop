from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.urls import reverse


def _absolute(path):
    host = settings.ALLOWED_HOSTS[0] if settings.ALLOWED_HOSTS else "localhost"
    scheme = "http" if settings.DEBUG or host in ("localhost", "127.0.0.1") else "https"
    port = ":8000" if settings.DEBUG and host in ("localhost", "127.0.0.1") else ""
    return f"{scheme}://{host}{port}{path}"


def _ctx(order):
    return {
        "order": order,
        "shop": settings.SHOP_NAME,
        "order_url": _absolute(reverse("orders:confirmation", args=[order.public_id])),
    }


def send_order_confirmation(order):
    send_mail(
        f"{settings.SHOP_NAME} — order {order.number} confirmed",
        render_to_string("orders/emails/confirmation.txt", _ctx(order)),
        settings.DEFAULT_FROM_EMAIL,
        [order.email],
    )


def send_shipped(order):
    send_mail(
        f"{settings.SHOP_NAME} — order {order.number} is on its way",
        render_to_string("orders/emails/shipped.txt", _ctx(order)),
        settings.DEFAULT_FROM_EMAIL,
        [order.email],
    )


def send_owner_notification(order):
    if not settings.SHOP_EMAIL:
        return
    send_mail(
        f"New paid order {order.number} — ₹{order.total}",
        render_to_string("orders/emails/owner_new_order.txt", _ctx(order)),
        settings.DEFAULT_FROM_EMAIL,
        [settings.SHOP_EMAIL],
    )
