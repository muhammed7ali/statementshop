import hashlib
import hmac
import json
from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from core.testing import CHECKOUT_DATA, make_product
from orders.models import Order
from orders.services import expire_stale_orders

User = get_user_model()
PAY = dict(RAZORPAY_KEY_ID="rzp_test_x", RAZORPAY_KEY_SECRET="keysecret", RAZORPAY_WEBHOOK_SECRET="whsec", UPI_VPA="shop@upi")


def sign(secret, message):
    return hmac.new(secret.encode(), message.encode() if isinstance(message, str) else message, hashlib.sha256).hexdigest()


@override_settings(UPI_VPA="shop@upi", FREE_SHIPPING_THRESHOLD=5000, SHIPPING_FLAT_RATE=150, SHOP_EMAIL="owner@shop.in")
class OrderFlowBase(TestCase):
    def setUp(self):
        self.product = make_product("Wool Coat", 2000, variants=(("M", "Black", 5), ("L", "Black", 1)))
        self.m, self.l = self.product.variants.all()

    def add(self, variant, qty=1, client=None):
        return (client or self.client).post(reverse("cart:add"), {"variant_id": variant.pk, "quantity": qty})

    def checkout(self, client=None, **overrides):
        return (client or self.client).post(reverse("orders:checkout"), {**CHECKOUT_DATA, **overrides})

    def place(self, variant=None, qty=1, **overrides):
        self.add(variant or self.m, qty)
        r = self.checkout(**overrides)
        self.assertEqual(r.status_code, 302, getattr(r, "context", None) and r.context["form"].errors)
        return Order.objects.latest("id")


class CheckoutTests(OrderFlowBase):
    def test_empty_cart_redirects(self):
        self.assertRedirects(self.client.get(reverse("orders:checkout")), reverse("catalog:list"))

    def test_checkout_page_renders(self):
        self.add(self.m)
        r = self.client.get(reverse("orders:checkout"))
        self.assertContains(r, "Order summary")
        self.assertContains(r, "UPI QR code")

    def test_order_created_and_stock_decremented(self):
        order = self.place(qty=2)
        self.m.refresh_from_db()
        self.assertEqual(self.m.stock, 3)
        self.assertEqual(order.status, "pending")
        self.assertEqual(order.email, "buyer@example.com")
        self.assertEqual(order.phone, "9876543210")
        item = order.items.get()
        self.assertEqual((item.product_name, item.quantity, str(item.unit_price)), ("Wool Coat", 2, "2000.00"))
        self.assertEqual(self.client.session.get("cart"), {})  # cart cleared

    def test_shipping_rules(self):
        order = self.place(qty=1)  # 2000 < 5000 -> shipping 150
        self.assertEqual((order.subtotal, order.shipping_cost, order.total), (2000, 150, 2150))
        self.client.session.flush()
        c = Client()
        self.add(self.m, 3, client=c)  # 6000 >= 5000 -> free
        c.post(reverse("orders:checkout"), CHECKOUT_DATA)
        order2 = Order.objects.latest("id")
        self.assertEqual((order2.subtotal, order2.shipping_cost, order2.total), (6000, 0, 6000))

    def test_server_prices_not_client_prices(self):
        self.add(self.m)
        self.checkout(subtotal="1", total="1", price="1")
        self.assertEqual(Order.objects.get().total, 2150)

    def test_stock_changed_after_add_blocks_checkout(self):
        self.add(self.m, 3)
        self.m.stock = 1
        self.m.save()
        r = self.checkout()
        self.assertRedirects(r, reverse("orders:checkout"))  # back to review, nothing charged
        self.assertEqual(Order.objects.count(), 0)
        self.m.refresh_from_db()
        self.assertEqual(self.m.stock, 1)
        # the bag was corrected to what's really available, and confirming now works
        self.assertEqual(self.client.session["cart"], {str(self.m.pk): 1})
        self.assertContains(self.client.get(reverse("orders:checkout")), "Order summary")
        self.assertEqual(self.checkout().status_code, 302)
        self.assertEqual(Order.objects.get().items.get().quantity, 1)

    def test_item_sold_out_entirely_blocks_checkout(self):
        self.add(self.l, 1)
        self.l.stock = 0
        self.l.save()
        r = self.checkout()
        self.assertEqual(Order.objects.count(), 0)
        self.assertRedirects(r, reverse("catalog:list"))  # bag is now empty

    def test_last_unit_cannot_be_sold_twice(self):
        a, b = Client(), Client()
        self.add(self.l, 1, client=a)
        self.add(self.l, 1, client=b)
        a.post(reverse("orders:checkout"), CHECKOUT_DATA)
        self.assertEqual(Order.objects.count(), 1)
        b.post(reverse("orders:checkout"), CHECKOUT_DATA)
        self.assertEqual(Order.objects.count(), 1)
        self.l.refresh_from_db()
        self.assertEqual(self.l.stock, 0)

    def test_validation(self):
        self.add(self.m)
        for bad in ({"phone": "12345"}, {"phone": "5876543210"}, {"pincode": "12345"}, {"pincode": "012345"}, {"state": "Atlantis"}, {"email": "nope"}, {"payment_method": "cash"}):
            with self.subTest(bad=bad):
                r = self.checkout(**bad)
                self.assertEqual(r.status_code, 200)
                self.assertEqual(Order.objects.count(), 0)

    def test_phone_formats_accepted(self):
        for n, phone in enumerate(["+91 98765 43210", "09876543210", "98765-43210"]):
            c = Client()
            self.add(self.m, 1, client=c)
            c.post(reverse("orders:checkout"), {**CHECKOUT_DATA, "phone": phone})
            self.assertEqual(Order.objects.latest("id").phone, "9876543210")

    @override_settings(UPI_VPA="", RAZORPAY_KEY_ID="", RAZORPAY_KEY_SECRET="")
    def test_no_payment_methods_configured_blocks_checkout(self):
        self.add(self.m)
        r = self.checkout()
        self.assertEqual(Order.objects.count(), 0)
        self.assertContains(r, "aren&#x27;t set up")

    def test_logged_in_user_gets_order_and_prefill(self):
        u = User.objects.create_user("u@x.com", "pw-Strong-123", first_name="Asha", last_name="Rao")
        self.client.force_login(u)
        self.add(self.m)
        self.assertContains(self.client.get(reverse("orders:checkout")), 'value="u@x.com"')
        self.checkout()
        self.assertEqual(Order.objects.get().user, u)
        self.add(self.m)
        self.assertContains(self.client.get(reverse("orders:checkout")), "12 MG Road")  # remembered address


class UpiPaymentTests(OrderFlowBase):
    def test_pay_page_shows_qr_and_amount(self):
        order = self.place()
        r = self.client.get(reverse("orders:pay", args=[order.public_id]))
        self.assertContains(r, "<svg")
        self.assertContains(r, "shop@upi")
        self.assertContains(r, "₹2,150")

    def test_upi_uri_format(self):
        from orders.payments import upi_uri
        order = self.place()
        uri = upi_uri(order)
        self.assertTrue(uri.startswith("upi://pay?pa=shop%40upi"))
        self.assertIn("am=2150.00", uri)
        self.assertIn("cu=INR", uri)
        self.assertIn(order.number, uri)

    def test_reference_saved_but_order_stays_pending(self):
        order = self.place()
        r = self.client.post(reverse("orders:upi_reference", args=[order.public_id]), {"reference": "412345678901"})
        self.assertRedirects(r, order.get_absolute_url())
        order.refresh_from_db()
        self.assertEqual((order.upi_reference, order.status), ("412345678901", "pending"))

    def test_bad_reference_rejected(self):
        order = self.place()
        for bad in ("short", "has space 123456", "<script>alert(1)</script>"):
            self.client.post(reverse("orders:upi_reference", args=[order.public_id]), {"reference": bad})
        order.refresh_from_db()
        self.assertEqual(order.upi_reference, "")

    def test_paid_order_pay_page_redirects_to_confirmation(self):
        order = self.place()
        order.mark_paid()
        self.assertRedirects(self.client.get(reverse("orders:pay", args=[order.public_id])), order.get_absolute_url())

    def test_confirmation_unknown_uuid_404(self):
        import uuid
        self.assertEqual(self.client.get(reverse("orders:confirmation", args=[uuid.uuid4()])).status_code, 404)


@override_settings(**PAY)
class RazorpayTests(OrderFlowBase):
    def razorpay_order(self):
        self.add(self.m)
        self.checkout(payment_method="razorpay")
        return Order.objects.get()

    @mock.patch("orders.payments.razorpay.Client")
    def test_pay_page_creates_razorpay_order_once(self, client_cls):
        client_cls.return_value.order.create.return_value = {"id": "order_ABC"}
        order = self.razorpay_order()
        r = self.client.get(reverse("orders:pay", args=[order.public_id]))
        self.assertContains(r, "rzp-config")
        self.assertContains(r, "order_ABC")
        self.client.get(reverse("orders:pay", args=[order.public_id]))
        self.assertEqual(client_cls.return_value.order.create.call_count, 1)
        payload = client_cls.return_value.order.create.call_args[0][0]
        self.assertEqual((payload["amount"], payload["currency"]), (215000, "INR"))

    @mock.patch("orders.payments.razorpay.Client")
    def test_razorpay_outage_is_handled(self, client_cls):
        client_cls.return_value.order.create.side_effect = Exception("network down")
        order = self.razorpay_order()
        r = self.client.get(reverse("orders:pay", args=[order.public_id]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "temporarily unavailable")
        self.assertContains(r, "UPI QR")  # offers a fallback

    def test_switch_to_upi(self):
        order = self.razorpay_order()
        self.client.post(reverse("orders:switch_to_upi", args=[order.public_id]))
        order.refresh_from_db()
        self.assertEqual(order.payment_method, "upi")

    def _paid_order(self):
        order = self.razorpay_order()
        order.razorpay_order_id = "order_ABC"
        order.save()
        return order

    def test_verify_with_valid_signature_marks_paid(self):
        order = self._paid_order()
        sig = sign("keysecret", "order_ABC|pay_123")
        r = self.client.post(reverse("orders:razorpay_verify"), {"razorpay_order_id": "order_ABC", "razorpay_payment_id": "pay_123", "razorpay_signature": sig})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["ok"])
        order.refresh_from_db()
        self.assertEqual((order.status, order.razorpay_payment_id), ("paid", "pay_123"))
        self.assertIsNotNone(order.paid_at)

    def test_verify_with_forged_signature_rejected(self):
        order = self._paid_order()
        for sig in ("", "deadbeef", sign("wrong-secret", "order_ABC|pay_123")):
            r = self.client.post(reverse("orders:razorpay_verify"), {"razorpay_order_id": "order_ABC", "razorpay_payment_id": "pay_123", "razorpay_signature": sig})
            self.assertEqual(r.status_code, 400)
        order.refresh_from_db()
        self.assertEqual(order.status, "pending")

    def test_verify_unknown_order_rejected(self):
        sig = sign("keysecret", "order_NOPE|pay_1")
        r = self.client.post(reverse("orders:razorpay_verify"), {"razorpay_order_id": "order_NOPE", "razorpay_payment_id": "pay_1", "razorpay_signature": sig})
        self.assertEqual(r.status_code, 400)

    def _webhook(self, body, secret="whsec", sig=None):
        raw = json.dumps(body)
        return self.client.post(
            reverse("orders:razorpay_webhook"), raw, content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE=sig if sig is not None else sign(secret, raw),
        )

    def _event(self, amount=215000, status="captured", event="payment.captured"):
        return {"event": event, "payload": {"payment": {"entity": {"id": "pay_W1", "order_id": "order_ABC", "amount": amount, "status": status}}}}

    def test_webhook_marks_paid_even_without_browser(self):
        order = self._paid_order()
        self.assertEqual(self._webhook(self._event()).status_code, 200)
        order.refresh_from_db()
        self.assertEqual((order.status, order.razorpay_payment_id), ("paid", "pay_W1"))

    def test_webhook_bad_signature_rejected(self):
        order = self._paid_order()
        self.assertEqual(self._webhook(self._event(), sig="nope").status_code, 400)
        self.assertEqual(self._webhook(self._event(), secret="other").status_code, 400)
        order.refresh_from_db()
        self.assertEqual(order.status, "pending")

    def test_webhook_amount_mismatch_flags_not_pays(self):
        order = self._paid_order()
        self._webhook(self._event(amount=100))
        order.refresh_from_db()
        self.assertEqual(order.status, "pending")
        self.assertTrue(order.needs_attention)

    def test_webhook_ignores_uncaptured_and_other_events(self):
        order = self._paid_order()
        self._webhook(self._event(status="authorized"))
        self._webhook({"event": "refund.processed", "payload": {}})
        order.refresh_from_db()
        self.assertEqual(order.status, "pending")

    @override_settings(RAZORPAY_WEBHOOK_SECRET="")
    def test_webhook_rejected_when_secret_not_configured(self):
        order = self._paid_order()
        self.assertEqual(self._webhook(self._event(), sig=sign("", json.dumps(self._event()))).status_code, 400)

    def test_webhook_and_verify_both_arriving_is_idempotent(self):
        order = self._paid_order()
        with self.captureOnCommitCallbacks(execute=True):
            self._webhook(self._event())
            sig = sign("keysecret", "order_ABC|pay_W1")
            self.client.post(reverse("orders:razorpay_verify"), {"razorpay_order_id": "order_ABC", "razorpay_payment_id": "pay_W1", "razorpay_signature": sig})
        self.assertEqual(len(mail.outbox), 2)  # one customer email + one owner email, not doubled

    def test_webhook_get_not_allowed(self):
        self.assertEqual(self.client.get(reverse("orders:razorpay_webhook")).status_code, 405)


class LifecycleTests(OrderFlowBase):
    def test_mark_paid_sends_emails_once(self):
        order = self.place()
        with self.captureOnCommitCallbacks(execute=True):
            self.assertTrue(order.mark_paid(reference="UTR123456789"))
            self.assertFalse(order.mark_paid())
        self.assertEqual([m.to for m in mail.outbox], [["buyer@example.com"], ["owner@shop.in"]])
        self.assertIn(order.number, mail.outbox[0].subject)
        self.assertIn("2,150", mail.outbox[0].body.replace("Rs. ", "").replace("2150", "2,150"))

    def test_cancel_restores_stock_once(self):
        order = self.place(qty=2)
        self.assertTrue(order.cancel("changed mind"))
        self.assertFalse(order.cancel())
        self.m.refresh_from_db()
        self.assertEqual(self.m.stock, 5)
        self.assertEqual(order.status, "cancelled")

    def test_cannot_cancel_shipped(self):
        order = self.place()
        order.mark_paid()
        order.mark_shipped("DTDC", "T1")
        self.assertFalse(order.cancel())

    def test_ship_only_from_paid_and_deliver_only_from_shipped(self):
        order = self.place()
        self.assertFalse(order.mark_shipped("X", "1"))
        self.assertFalse(order.mark_delivered())
        order.mark_paid()
        with self.captureOnCommitCallbacks(execute=True):
            self.assertTrue(order.mark_shipped("DTDC", "T123"))
        self.assertIn("T123", mail.outbox[-1].body)
        self.assertTrue(order.mark_delivered())
        self.assertEqual(order.status, "delivered")

    def test_expire_stale_orders(self):
        old = self.place()
        Order.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(hours=30))
        self.m.refresh_from_db()
        self.assertEqual(self.m.stock, 4)
        self.assertEqual(expire_stale_orders(), 1)
        old.refresh_from_db()
        self.assertEqual(old.status, "cancelled")
        self.m.refresh_from_db()
        self.assertEqual(self.m.stock, 5)  # returned
        self.place()  # a fresh order is not expired
        self.assertEqual(expire_stale_orders(), 0)

    def test_checkout_itself_releases_abandoned_orders(self):
        old = self.place(variant=self.l)  # takes the last unit of L
        Order.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(hours=30))
        other = Client()
        self.add(self.m, 1, client=other)  # any checkout triggers housekeeping
        other.post(reverse("orders:checkout"), CHECKOUT_DATA)
        self.l.refresh_from_db()
        self.assertEqual(self.l.stock, 1)

    def test_paid_orders_never_expire(self):
        order = self.place()
        order.mark_paid()
        Order.objects.filter(pk=order.pk).update(created_at=timezone.now() - timedelta(days=5))
        self.assertEqual(expire_stale_orders(), 0)

    def test_payment_after_expiry_reclaims_stock(self):
        order = self.place(qty=2)
        order.cancel("expired")
        self.assertTrue(order.mark_paid())
        order.refresh_from_db()
        self.m.refresh_from_db()
        self.assertEqual((order.status, self.m.stock, order.needs_attention), ("paid", 3, False))

    def test_payment_after_expiry_with_no_stock_flags_attention(self):
        order = self.place(variant=self.l, qty=1)  # takes the last unit
        order.cancel("expired")
        other = Client()
        self.add(self.l, 1, client=other)
        other.post(reverse("orders:checkout"), CHECKOUT_DATA)  # someone else buys it
        self.assertTrue(order.mark_paid())
        order.refresh_from_db()
        self.assertEqual(order.status, "paid")
        self.assertTrue(order.needs_attention)
        self.assertIn("ATTENTION", order.notes)

    def test_order_numbers_are_unique_and_formatted(self):
        numbers = {self.place().number for _ in range(3)}
        self.assertEqual(len(numbers), 3)
        for n in numbers:
            self.assertRegex(n, r"^SM\d{6}$")


class CustomerAccessTests(OrderFlowBase):
    def test_order_history_requires_login(self):
        self.assertEqual(self.client.get(reverse("orders:list")).status_code, 302)

    def test_user_sees_only_own_orders(self):
        alice = User.objects.create_user("alice@x.com", "pw-Strong-123")
        bob = User.objects.create_user("bob@x.com", "pw-Strong-123")
        self.client.force_login(alice)
        order = self.place()
        self.assertContains(self.client.get(reverse("orders:list")), order.number)
        self.assertContains(self.client.get(reverse("orders:detail", args=[order.number])), order.number)
        self.client.force_login(bob)
        self.assertEqual(self.client.get(reverse("orders:detail", args=[order.number])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("orders:list")), order.number)

    def test_guest_order_not_visible_in_any_account(self):
        order = self.place()
        u = User.objects.create_user("buyer@example.com", "pw-Strong-123")  # same email, never verified
        self.client.force_login(u)
        self.assertEqual(self.client.get(reverse("orders:detail", args=[order.number])).status_code, 404)
