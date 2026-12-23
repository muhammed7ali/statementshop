import logging
import secrets
import uuid

from django.conf import settings
from django.db import models, transaction
from django.db.models import F
from django.urls import reverse
from django.utils import timezone

logger = logging.getLogger(__name__)


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Awaiting payment"
        PAID = "paid", "Paid"
        SHIPPED = "shipped", "Shipped"
        DELIVERED = "delivered", "Delivered"
        CANCELLED = "cancelled", "Cancelled"

    class PaymentMethod(models.TextChoices):
        RAZORPAY = "razorpay", "Pay online (UPI, cards, netbanking)"
        UPI = "upi", "UPI QR code"

    PAID_STATES = (Status.PAID, Status.SHIPPED, Status.DELIVERED)

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    number = models.CharField(max_length=20, unique=True, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="orders")

    email = models.EmailField()
    phone = models.CharField(max_length=15)
    full_name = models.CharField(max_length=150)
    address_line1 = models.CharField(max_length=200)
    address_line2 = models.CharField(max_length=200, blank=True)
    city = models.CharField(max_length=80)
    state = models.CharField(max_length=80)
    pincode = models.CharField(max_length=6)

    subtotal = models.DecimalField(max_digits=12, decimal_places=2)
    shipping_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2)

    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING, db_index=True)
    payment_method = models.CharField(max_length=10, choices=PaymentMethod.choices)
    razorpay_order_id = models.CharField(max_length=60, blank=True, db_index=True)
    razorpay_payment_id = models.CharField(max_length=60, blank=True)
    upi_reference = models.CharField("UPI transaction reference (UTR)", max_length=40, blank=True)

    paid_at = models.DateTimeField(null=True, blank=True)
    shipped_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    courier = models.CharField(max_length=80, blank=True)
    tracking_number = models.CharField(max_length=80, blank=True)

    notes = models.TextField(blank=True)
    needs_attention = models.BooleanField(default=False, help_text="Something needs the owner's review (see notes).")
    stock_restored = models.BooleanField(default=False, editable=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    # ---- identity ----------------------------------------------------------
    def save(self, *args, **kwargs):
        if not self.number:
            self.number = self._generate_number()
        super().save(*args, **kwargs)

    @classmethod
    def _generate_number(cls):
        while True:
            number = f"SM{100000 + secrets.randbelow(900000)}"
            if not cls.objects.filter(number=number).exists():
                return number

    def get_absolute_url(self):
        return reverse("orders:confirmation", args=[self.public_id])

    def __str__(self):
        return self.number

    @property
    def is_paid(self):
        return self.status in self.PAID_STATES

    @property
    def amount_paise(self):
        return int((self.total * 100).to_integral_value())

    # ---- stock helpers (call inside a transaction on a locked row) ---------
    def _restore_stock(self):
        from catalog.models import Variant

        for item in self.items.all():
            if item.variant_id:
                Variant.objects.filter(pk=item.variant_id).update(stock=F("stock") + item.quantity)

    def _reserve_stock(self):
        """Take stock again (payment arrived after expiry). Returns False if it can't be fully reserved."""
        from catalog.models import Variant

        items = [i for i in self.items.all() if i.variant_id]
        variants = {v.pk: v for v in Variant.objects.select_for_update().filter(pk__in=[i.variant_id for i in items])}
        if any(i.variant_id not in variants or variants[i.variant_id].stock < i.quantity for i in items):
            return False
        for item in items:
            Variant.objects.filter(pk=item.variant_id).update(stock=F("stock") - item.quantity)
        return True

    def _add_note(self, text):
        stamp = timezone.localtime().strftime("%d %b %Y %H:%M")
        self.notes = f"{self.notes}\n[{stamp}] {text}".strip()

    # ---- lifecycle ---------------------------------------------------------
    @transaction.atomic
    def mark_paid(self, payment_id="", reference=""):
        """Idempotent. Returns True only the first time the order becomes paid."""
        order = Order.objects.select_for_update().get(pk=self.pk)
        if order.status in self.PAID_STATES:
            self.refresh_from_db()
            return False
        if order.status == self.Status.CANCELLED and order.stock_restored:
            if order._reserve_stock():
                order.stock_restored = False
            else:
                order.needs_attention = True
                order._add_note("ATTENTION: payment arrived after this order expired and some items are now out of stock. Refund or arrange manually.")
        order.status = self.Status.PAID
        order.paid_at = timezone.now()
        order.cancelled_at = None
        if payment_id:
            order.razorpay_payment_id = payment_id
        if reference:
            order.upi_reference = reference
        order.save()
        self.refresh_from_db()
        pk = order.pk
        transaction.on_commit(lambda: _notify_paid(pk))
        return True

    @transaction.atomic
    def mark_shipped(self, courier="", tracking_number=""):
        order = Order.objects.select_for_update().get(pk=self.pk)
        if order.status != self.Status.PAID:
            self.refresh_from_db()
            return False
        order.status = self.Status.SHIPPED
        order.shipped_at = timezone.now()
        order.courier, order.tracking_number = courier, tracking_number
        order.save()
        self.refresh_from_db()
        pk = order.pk
        transaction.on_commit(lambda: _notify_shipped(pk))
        return True

    @transaction.atomic
    def mark_delivered(self):
        order = Order.objects.select_for_update().get(pk=self.pk)
        if order.status != self.Status.SHIPPED:
            self.refresh_from_db()
            return False
        order.status = self.Status.DELIVERED
        order.delivered_at = timezone.now()
        order.save()
        self.refresh_from_db()
        return True

    @transaction.atomic
    def cancel(self, reason=""):
        order = Order.objects.select_for_update().get(pk=self.pk)
        if order.status in (self.Status.SHIPPED, self.Status.DELIVERED, self.Status.CANCELLED):
            self.refresh_from_db()
            return False
        if not order.stock_restored:
            order._restore_stock()
            order.stock_restored = True
        order.status = self.Status.CANCELLED
        order.cancelled_at = timezone.now()
        if reason:
            order._add_note(f"Cancelled: {reason}")
        order.save()
        self.refresh_from_db()
        return True


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey("catalog.Variant", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    product_name = models.CharField(max_length=200)
    size = models.CharField(max_length=30, blank=True)
    color = models.CharField(max_length=50, blank=True)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField()
    image_url = models.CharField(max_length=500, blank=True)

    @property
    def line_total(self):
        return self.unit_price * self.quantity

    @property
    def variant_label(self):
        return f"{self.color} / {self.size}" if self.color else self.size

    def __str__(self):
        return f"{self.quantity} × {self.product_name}"


def _notify_paid(order_pk):
    from . import emails

    try:
        emails.send_order_confirmation(Order.objects.get(pk=order_pk))
        emails.send_owner_notification(Order.objects.get(pk=order_pk))
    except Exception:  # never let an email problem break a payment
        logger.exception("Could not send paid-order emails for order %s", order_pk)


def _notify_shipped(order_pk):
    from . import emails

    try:
        emails.send_shipped(Order.objects.get(pk=order_pk))
    except Exception:
        logger.exception("Could not send shipped email for order %s", order_pk)
