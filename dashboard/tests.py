import io
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from catalog.models import Product
from core.testing import CHECKOUT_DATA, make_category, make_product
from orders.models import Order

User = get_user_model()
TMP_MEDIA = tempfile.mkdtemp()


def png(name="photo.png", size=(40, 40)):
    buf = io.BytesIO()
    Image.new("RGB", size, "red").save(buf, "PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


class AccessTests(TestCase):
    URLS = ["dashboard:overview", "dashboard:products", "dashboard:product_new", "dashboard:orders"]

    def test_anonymous_redirected_to_login(self):
        for name in self.URLS:
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 302, name)
            self.assertIn("/account/login/", r["Location"])

    def test_customer_forbidden(self):
        self.client.force_login(User.objects.create_user("c@x.com", "pw-Strong-123"))
        for name in self.URLS:
            self.assertEqual(self.client.get(reverse(name)).status_code, 403, name)

    def test_staff_allowed(self):
        self.client.force_login(User.objects.create_user("s@x.com", "pw-Strong-123", is_staff=True))
        for name in self.URLS:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_customer_cannot_post_actions(self):
        p = make_product()
        self.client.force_login(User.objects.create_user("c@x.com", "pw-Strong-123"))
        self.assertEqual(self.client.post(reverse("dashboard:product_delete", args=[p.pk])).status_code, 403)
        self.assertTrue(Product.objects.filter(pk=p.pk).exists())


@override_settings(MEDIA_ROOT=TMP_MEDIA, UPI_VPA="shop@upi", SHOP_EMAIL="")
class DashboardTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.staff = User.objects.create_user("owner@x.com", "pw-Strong-123", is_staff=True)
        self.client.force_login(self.staff)
        self.category = make_category("Outerwear")

    def form_data(self, **over):
        data = {
            "name": "Linen Shirt", "category": self.category.pk, "subcategory": "Casual", "price": "1999.00",
            "sku": "SM-1", "description": "Nice.", "details": "100% linen\nMade in India",
            "is_featured": "on", "is_active": "on",
            "variants-TOTAL_FORMS": "2", "variants-INITIAL_FORMS": "0", "variants-MIN_NUM_FORMS": "1", "variants-MAX_NUM_FORMS": "1000",
            "variants-0-size": "M", "variants-0-color_name": "White", "variants-0-color_hex": "#ffffff", "variants-0-stock": "4",
            "variants-1-size": "L", "variants-1-color_name": "White", "variants-1-color_hex": "#ffffff", "variants-1-stock": "0",
            "images-TOTAL_FORMS": "0", "images-INITIAL_FORMS": "0", "images-MIN_NUM_FORMS": "0", "images-MAX_NUM_FORMS": "1000",
            "new_images": [png("a.png"), png("b.png")],
        }
        data.update(over)
        return data

    def test_create_product_with_images_and_variants(self):
        r = self.client.post(reverse("dashboard:product_new"), self.form_data())
        self.assertRedirects(r, reverse("dashboard:products"))
        p = Product.objects.get(name="Linen Shirt")
        self.assertEqual([v.stock for v in p.variants.all()], [4, 0])
        self.assertEqual(p.images.count(), 2)
        self.assertEqual([i.position for i in p.images.all()], [1, 2])
        self.assertTrue(p.images.first().image.name.startswith("products/"))
        self.assertEqual(p.detail_lines, ["100% linen", "Made in India"])
        self.assertContains(self.client.get(p.get_absolute_url()), "Linen Shirt")

    def test_product_without_photo_rejected(self):
        r = self.client.post(reverse("dashboard:product_new"), self.form_data(new_images=[]))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Product.objects.count(), 0)

    def test_non_image_upload_rejected(self):
        fake = SimpleUploadedFile("evil.png", b"<?php echo 1; ?>", content_type="image/png")
        r = self.client.post(reverse("dashboard:product_new"), self.form_data(new_images=[fake]))
        self.assertEqual(Product.objects.count(), 0)

    def test_oversized_upload_rejected(self):
        big = SimpleUploadedFile("big.png", png().read() + b"0" * (5 * 1024 * 1024 + 1), content_type="image/png")
        self.client.post(reverse("dashboard:product_new"), self.form_data(new_images=[big]))
        self.assertEqual(Product.objects.count(), 0)

    def test_invalid_price_and_duplicate_variant_rejected(self):
        self.client.post(reverse("dashboard:product_new"), self.form_data(price="0"))
        self.client.post(reverse("dashboard:product_new"), self.form_data(**{"variants-1-size": "M"}))
        self.assertEqual(Product.objects.count(), 0)

    def test_requires_at_least_one_variant(self):
        r = self.client.post(reverse("dashboard:product_new"), self.form_data(**{"variants-TOTAL_FORMS": "0"}))
        self.assertEqual(Product.objects.count(), 0)

    def test_bad_color_rejected(self):
        self.client.post(reverse("dashboard:product_new"), self.form_data(**{"variants-0-color_hex": "red"}))
        self.assertEqual(Product.objects.count(), 0)

    def test_edit_product_updates_stock_and_keeps_images(self):
        self.client.post(reverse("dashboard:product_new"), self.form_data())
        p = Product.objects.get()
        v0, v1 = p.variants.all()
        i0, i1 = p.images.all()
        edit = self.form_data(
            price="2500", new_images=[],
            **{
                "variants-TOTAL_FORMS": "2", "variants-INITIAL_FORMS": "2",
                "variants-0-id": v0.pk, "variants-0-product": p.pk, "variants-0-stock": "9",
                "variants-1-id": v1.pk, "variants-1-product": p.pk, "variants-1-DELETE": "on",
                "images-TOTAL_FORMS": "2", "images-INITIAL_FORMS": "2",
                "images-0-id": i0.pk, "images-0-product": p.pk, "images-0-position": "2",
                "images-1-id": i1.pk, "images-1-product": p.pk, "images-1-position": "1",
            },
        )
        r = self.client.post(reverse("dashboard:product_edit", args=[p.pk]), edit)
        self.assertRedirects(r, reverse("dashboard:products"))
        p.refresh_from_db()
        self.assertEqual(str(p.price), "2500.00")
        self.assertEqual([v.stock for v in p.variants.all()], [9])
        self.assertEqual(p.images.first().pk, i1.pk)  # reordered: second image is now main

    def test_toggle_and_delete(self):
        p = make_product()
        self.client.post(reverse("dashboard:product_toggle", args=[p.pk]))
        p.refresh_from_db()
        self.assertFalse(p.is_active)
        self.assertEqual(self.client.get(p.get_absolute_url()).status_code, 404)
        self.client.post(reverse("dashboard:product_delete", args=[p.pk]))
        self.assertFalse(Product.objects.exists())

    def test_deleting_product_keeps_past_orders(self):
        p = make_product(variants=(("M", "", 5),))
        c = Client()
        c.post(reverse("cart:add"), {"variant_id": p.variants.get().pk, "quantity": 1})
        c.post(reverse("orders:checkout"), CHECKOUT_DATA)
        self.client.post(reverse("dashboard:product_delete", args=[p.pk]))
        order = Order.objects.get()
        self.assertEqual(order.items.get().product_name, "Wool Coat")
        self.assertEqual(self.client.get(reverse("dashboard:order_detail", args=[order.number])).status_code, 200)

    def _order(self):
        p = make_product(variants=(("M", "", 5),))
        c = Client()
        c.post(reverse("cart:add"), {"variant_id": p.variants.get().pk, "quantity": 1})
        c.post(reverse("orders:checkout"), CHECKOUT_DATA)
        return Order.objects.get()

    def act(self, order, action, **extra):
        return self.client.post(reverse("dashboard:order_action", args=[order.number]), {"action": action, **extra})

    def test_order_workflow(self):
        order = self._order()
        self.assertEqual(self.client.get(reverse("dashboard:order_detail", args=[order.number])).status_code, 200)
        self.act(order, "mark_paid", reference="UTR998877665544")
        order.refresh_from_db()
        self.assertEqual((order.status, order.upi_reference), ("paid", "UTR998877665544"))
        self.act(order, "ship", courier="Delhivery", tracking_number="D123")
        order.refresh_from_db()
        self.assertEqual((order.status, order.courier), ("shipped", "Delhivery"))
        self.act(order, "deliver")
        order.refresh_from_db()
        self.assertEqual(order.status, "delivered")

    def test_cannot_ship_unpaid(self):
        order = self._order()
        self.act(order, "ship", courier="X", tracking_number="1")
        order.refresh_from_db()
        self.assertEqual(order.status, "pending")

    def test_cancel_and_note_and_unknown_action(self):
        order = self._order()
        self.act(order, "note", note="Called customer")
        self.act(order, "cancel", reason="Out of stock")
        self.act(order, "bogus")
        order.refresh_from_db()
        self.assertEqual(order.status, "cancelled")
        self.assertIn("Called customer", order.notes)
        self.assertIn("Out of stock", order.notes)

    def test_order_filters_and_search(self):
        order = self._order()
        r = self.client.get(reverse("dashboard:orders") + "?status=pending&q=" + order.number)
        self.assertContains(r, order.number)
        self.assertNotContains(self.client.get(reverse("dashboard:orders") + "?status=shipped"), order.number)

    def test_overview_stats(self):
        order = self._order()
        order.mark_paid()
        r = self.client.get(reverse("dashboard:overview"))
        self.assertEqual(r.context["to_ship"], 1)
        self.assertEqual(float(r.context["revenue_total"]), float(order.total))
        self.assertEqual(len(r.context["bars"]), 7)

    def test_actions_require_post(self):
        order = self._order()
        self.assertEqual(self.client.get(reverse("dashboard:order_action", args=[order.number])).status_code, 405)


class CategoryDashboardTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_user("owner@x.com", "pw-Strong-123", is_staff=True))
        self.cat = make_category("Outerwear")
        self.url = reverse("dashboard:categories")

    def data(self, **over):
        d = {
            "cat-TOTAL_FORMS": "2", "cat-INITIAL_FORMS": "1", "cat-MIN_NUM_FORMS": "0", "cat-MAX_NUM_FORMS": "1000",
            "cat-0-id": self.cat.pk, "cat-0-name": "Outerwear", "cat-0-position": "0", "cat-0-is_active": "on",
            # A browser pre-checks "Visible" on the blank new-category row, so an untouched row is ignored.
            "cat-1-id": "", "cat-1-name": "", "cat-1-position": "0", "cat-1-is_active": "on",
        }
        d.update(over)
        return d

    def test_page_and_anonymous_blocked(self):
        self.assertEqual(self.client.get(self.url).status_code, 200)
        from django.test import Client
        self.assertEqual(Client().get(self.url).status_code, 302)

    def test_add_category_appears_in_shop_menu(self):
        r = self.client.post(self.url, self.data(**{"cat-1-name": "Knitwear", "cat-1-is_active": "on"}))
        self.assertRedirects(r, self.url)
        from catalog.models import Category
        new = Category.objects.get(name="Knitwear")
        self.assertEqual(new.slug, "knitwear")
        self.assertContains(self.client.get(reverse("core:home")), "/shop/c/knitwear/")

    def test_blank_extra_row_is_ignored(self):
        r = self.client.post(self.url, self.data())
        self.assertRedirects(r, self.url)  # saved successfully, not blocked by the empty row
        from catalog.models import Category
        self.assertEqual(Category.objects.count(), 1)

    def test_duplicate_name_rejected(self):
        self.client.post(self.url, self.data(**{"cat-1-name": "Outerwear", "cat-1-is_active": "on"}))
        from catalog.models import Category
        self.assertEqual(Category.objects.count(), 1)

    def test_hiding_category_hides_its_products(self):
        p = make_product("Coat", category=self.cat)
        r = self.client.post(self.url, self.data(**{"cat-0-is_active": ""}))
        self.assertRedirects(r, self.url)
        self.assertEqual(self.client.get(p.get_absolute_url()).status_code, 404)
        self.assertEqual(self.client.get(self.cat.get_absolute_url()).status_code, 404)

    def test_rename_keeps_slug_stable_for_existing_links(self):
        r = self.client.post(self.url, self.data(**{"cat-0-name": "Coats & Jackets"}))
        self.assertRedirects(r, self.url)
        self.cat.refresh_from_db()
        self.assertEqual((self.cat.name, self.cat.slug), ("Coats & Jackets", "outerwear"))
