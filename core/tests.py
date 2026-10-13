from decimal import Decimal

from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from core.templatetags.shop_tags import inr
from core.testing import make_product


class InrFilterTests(TestCase):
    def test_indian_grouping(self):
        self.assertEqual(inr(999), "₹999")
        self.assertEqual(inr(1000), "₹1,000")
        self.assertEqual(inr(103800), "₹1,03,800")
        self.assertEqual(inr(100000), "₹1,00,000")
        self.assertEqual(inr(12345678), "₹1,23,45,678")
        self.assertEqual(inr(Decimal("1250.50")), "₹1,250.50")
        self.assertEqual(inr(Decimal("0")), "₹0")

    def test_bad_input(self):
        self.assertEqual(inr("abc"), "")
        self.assertEqual(inr(None), "")


class StaticPageTests(TestCase):
    def test_pages_render(self):
        make_product()
        for name in ["core:home", "core:contact", "core:privacy", "core:terms", "core:shipping", "catalog:list", "catalog:search", "accounts:login", "accounts:register"]:
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_robots_sitemap_health(self):
        p = make_product()
        robots = self.client.get("/robots.txt")
        self.assertContains(robots, "Disallow: /dashboard/")
        self.assertContains(robots, "Sitemap:")
        sitemap = self.client.get("/sitemap.xml")
        self.assertContains(sitemap, p.get_absolute_url())
        self.assertContains(self.client.get("/healthz"), "ok")

    def test_404(self):
        self.assertEqual(self.client.get("/definitely-not-here/").status_code, 404)

    def test_hidden_product_not_in_sitemap(self):
        p = make_product(active=False)
        self.assertNotContains(self.client.get("/sitemap.xml"), p.get_absolute_url())

    @override_settings(SHOP_EMAIL="owner@shop.in")
    def test_contact_form_sends_mail(self):
        r = self.client.post(reverse("core:contact"), {"name": "A", "email": "a@b.com", "message": "Hello", "website": ""})
        self.assertRedirects(r, reverse("core:contact"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["owner@shop.in"])

    @override_settings(SHOP_EMAIL="owner@shop.in")
    def test_contact_honeypot_blocks_bots(self):
        r = self.client.post(reverse("core:contact"), {"name": "A", "email": "a@b.com", "message": "Hi", "website": "http://spam"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)
