from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from catalog.models import Variant

from .models import Order, OrderItem
from .pricing import totals


class CheckoutError(Exception):
    def __init__(self, messages):
        self.messages = messages if isinstance(messages, (list, tuple)) else [messages]
        super().__init__("; ".join(self.messages))


@transaction.atomic
def create_order(*, cart, data, user=None):
    """
    Turn the session cart into an Order, atomically:
    lock the variant rows, verify stock, take stock, snapshot prices.
    Prices and totals are always recomputed here from the database.
    """
    if not cart.data:
        raise CheckoutError("Your bag is empty.")

    wanted = {int(k): int(v) for k, v in cart.data.items()}
    variants = {
        v.pk: v
        for v in Variant.objects.select_for_update(of=("self",))
        .select_related("product")
        .filter(pk__in=sorted(wanted), product__is_active=True, product__category__is_active=True)
    }

    problems = []
    for vid in sorted(wanted):
        v, qty = variants.get(vid), wanted[vid]
        if v is None:
            problems.append("An item in your bag is no longer available and was removed.")
        elif v.stock < qty:
            left = f"only {v.stock} left" if v.stock else "sold out"
            problems.append(f"{v.product.name} ({v.label}): {left}.")
    if problems:
        raise CheckoutError(problems)

    subtotal = sum((variants[vid].product.price * qty for vid, qty in wanted.items()), start=0)
    subtotal, shipping, total = totals(subtotal)

    order = Order.objects.create(
        user=user if user and user.is_authenticated else None,
        email=data["email"],
        phone=data["phone"],
        full_name=data["full_name"],
        address_line1=data["address_line1"],
        address_line2=data.get("address_line2", ""),
        city=data["city"],
        state=data["state"],
        pincode=data["pincode"],
        subtotal=subtotal,
        shipping_cost=shipping,
        total=total,
        payment_method=data["payment_method"],
    )
    for vid in sorted(wanted):
        v, qty = variants[vid], wanted[vid]
        OrderItem.objects.create(
            order=order,
            variant=v,
            product_name=v.product.name,
            size=v.size,
            color=v.color_name,
            unit_price=v.product.price,
            quantity=qty,
            image_url=v.product.main_image_url,
        )
        Variant.objects.filter(pk=v.pk).update(stock=F("stock") - qty)
    return order


def expire_stale_orders():
    """Cancel unpaid orders older than the expiry window and return their stock."""
    cutoff = timezone.now() - timedelta(hours=settings.PENDING_ORDER_EXPIRY_HOURS)
    count = 0
    for order in Order.objects.filter(status=Order.Status.PENDING, created_at__lt=cutoff):
        if order.cancel(reason="Payment not received in time (auto-expired)."):
            count += 1
    return count
