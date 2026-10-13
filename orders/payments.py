import hashlib
import hmac
import logging
from urllib.parse import quote, urlencode

import razorpay
import segno
from django.conf import settings

from .models import Order

logger = logging.getLogger(__name__)


def razorpay_enabled():
    return bool(settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET)


def upi_enabled():
    return bool(settings.UPI_VPA)


def available_methods():
    methods = []
    if razorpay_enabled():
        methods.append((Order.PaymentMethod.RAZORPAY, Order.PaymentMethod.RAZORPAY.label))
    if upi_enabled():
        methods.append((Order.PaymentMethod.UPI, Order.PaymentMethod.UPI.label))
    return methods


# ---- Razorpay ---------------------------------------------------------------
def ensure_razorpay_order(order):
    """Create the Razorpay order once and remember its id."""
    if order.razorpay_order_id:
        return order.razorpay_order_id
    client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
    data = client.order.create(
        {
            "amount": order.amount_paise,
            "currency": "INR",
            "receipt": order.number,
            "notes": {"order_number": order.number},
        }
    )
    order.razorpay_order_id = data["id"]
    order.save(update_fields=["razorpay_order_id", "updated_at"])
    return order.razorpay_order_id


def _hmac_hex(secret, message):
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def verify_checkout_signature(razorpay_order_id, razorpay_payment_id, signature):
    """Signature Razorpay Checkout returns to the browser after a successful payment."""
    if not (razorpay_order_id and razorpay_payment_id and signature and settings.RAZORPAY_KEY_SECRET):
        return False
    expected = _hmac_hex(settings.RAZORPAY_KEY_SECRET, f"{razorpay_order_id}|{razorpay_payment_id}".encode())
    return hmac.compare_digest(expected, signature)


def verify_webhook_signature(body: bytes, signature: str):
    if not (signature and settings.RAZORPAY_WEBHOOK_SECRET):
        return False
    return hmac.compare_digest(_hmac_hex(settings.RAZORPAY_WEBHOOK_SECRET, body), signature)


# ---- Manual UPI QR -----------------------------------------------------------
def upi_uri(order):
    params = {
        "pa": settings.UPI_VPA,
        "pn": settings.UPI_PAYEE_NAME,
        "am": f"{order.total:.2f}",
        "cu": "INR",
        "tn": f"Order {order.number}",
        "tr": order.number,
    }
    return "upi://pay?" + urlencode(params, quote_via=quote)


def upi_qr_svg(order):
    return segno.make(upi_uri(order), error="m").svg_inline(scale=5, border=2, dark="#1a1a1a", light="#ffffff")
