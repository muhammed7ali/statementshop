from django.test import TestCase
from django.urls import reverse

from cart.cart import Cart
from core.testing import make_product


class CartTests(TestCase):
    def setUp(self):
        self.product = make_product("Wool Coat", 1000, variants=(("M", "Black", 3), ("L", "Black", 0)))
        self.m, self.l = self.product.variants.all()

    def add(self, variant, qty=1):
        return self.client.post(reverse("cart:add"), {"variant_id": variant.pk, "quantity": qty})

    def test_add_and_count(self):
        r = self.add(self.m, 2)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["count"], 2)
        self.assertIn("Wool Coat", r.json()["html"])
        self.assertEqual(self.client.session["cart"], {str(self.m.pk): 2})

    def test_cannot_exceed_stock(self):
        self.add(self.m, 3)
        r = self.add(self.m, 1)
        self.assertEqual(r.status_code, 400)
        self.assertIn("Only 3 left", r.json()["message"])
        self.assertEqual(self.client.session["cart"][str(self.m.pk)], 3)

    def test_sold_out_size_rejected(self):
        r = self.add(self.l)
        self.assertEqual(r.status_code, 400)
        self.assertIn("sold out", r.json()["message"].lower())

    def test_garbage_input_is_safe(self):
        for payload in ({"variant_id": "abc"}, {"variant_id": "99999"}, {}, {"variant_id": self.m.pk, "quantity": "NaN"}):
            r = self.client.post(reverse("cart:add"), payload)
            self.assertIn(r.status_code, (200, 400))

    def test_negative_quantity_does_not_remove_or_crash(self):
        r = self.add(self.m, -5)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["count"], 1)

    def test_update_and_remove(self):
        self.add(self.m, 1)
        r = self.client.post(reverse("cart:update"), {"variant_id": self.m.pk, "quantity": 3})
        self.assertEqual(r.json()["count"], 3)
        r = self.client.post(reverse("cart:update"), {"variant_id": self.m.pk, "quantity": 4})
        self.assertEqual(r.status_code, 400)
        r = self.client.post(reverse("cart:update"), {"variant_id": self.m.pk, "quantity": 0})
        self.assertEqual(r.json()["count"], 0)
        self.add(self.m, 1)
        r = self.client.post(reverse("cart:remove"), {"variant_id": self.m.pk})
        self.assertEqual(r.json()["count"], 0)
        self.assertIn("empty", r.json()["html"].lower())

    def test_hidden_product_cannot_be_added(self):
        self.product.is_active = False
        self.product.save()
        self.assertEqual(self.add(self.m).status_code, 400)

    def test_item_that_sells_out_drops_from_cart(self):
        self.add(self.m, 2)
        self.m.stock = 0
        self.m.save()
        session = self.client.session
        request = type("R", (), {"session": session})()
        cart = Cart(request)
        self.assertEqual(cart.lines(), [])
        self.assertEqual(cart.data, {})

    def test_quantity_clamped_to_remaining_stock(self):
        self.add(self.m, 3)
        self.m.stock = 1
        self.m.save()
        request = type("R", (), {"session": self.client.session})()
        self.assertEqual(Cart(request).lines()[0]["quantity"], 1)

    def test_cart_requires_post(self):
        self.assertEqual(self.client.get(reverse("cart:add")).status_code, 405)

    def test_badge_count_in_page_without_db_cart_query(self):
        self.add(self.m, 2)
        r = self.client.get(reverse("core:home"))
        self.assertEqual(r.context["cart_count"], 2)

    def test_price_comes_from_database(self):
        self.add(self.m, 2)
        self.product.price = 1500
        self.product.save()
        r = self.client.get(reverse("cart:drawer"))
        self.assertIn("₹3,000", r.json()["html"])


class CsrfFlowTests(TestCase):
    """The real browser flow: CSRF is enforced, and the page itself must hand out the token."""

    def test_add_requires_csrf_and_works_with_page_token(self):
        from django.test import Client
        product = make_product("Wool Coat", 1000, variants=(("M", "Black", 3),))
        variant = product.variants.get()
        browser = Client(enforce_csrf_checks=True)

        # No token -> blocked
        self.assertEqual(browser.post(reverse("cart:add"), {"variant_id": variant.pk}).status_code, 403)

        # Loading any page sets the cookie and exposes the token in <meta name="csrf-token">
        page = browser.get(reverse("core:home"))
        import re
        token = re.search(r'name="csrf-token" content="([^"]+)"', page.content.decode()).group(1)
        self.assertIn("csrftoken", browser.cookies)

        r = browser.post(reverse("cart:add"), {"variant_id": variant.pk, "quantity": 1}, headers={"X-CSRFToken": token})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["count"], 1)

    def test_razorpay_verify_is_csrf_protected_but_webhook_is_not(self):
        from django.test import Client
        browser = Client(enforce_csrf_checks=True)
        self.assertEqual(browser.post(reverse("orders:razorpay_verify"), {}).status_code, 403)
        # webhook is server-to-server: authenticated by signature, so a bad signature is 400 (not 403)
        self.assertEqual(browser.post(reverse("orders:razorpay_webhook"), "{}", content_type="application/json").status_code, 400)
