from django.test import TestCase
from django.urls import reverse

from catalog.models import Product
from core.testing import make_category, make_product


class CatalogTests(TestCase):
    def setUp(self):
        self.coats = make_category("Outerwear")
        self.shoes = make_category("Shoes")
        self.coat = make_product("Wool Coat", 9000, self.coats, variants=(("M", "Black", 3), ("L", "Black", 0)))
        self.boot = make_product("Leather Boot", 5000, self.shoes, variants=(("42", "", 2),))
        self.sold = make_product("Gone Tote", 3000, self.coats, variants=(("One Size", "", 0),))
        self.hidden = make_product("Secret", 100, self.coats, active=False)

    def test_list_shows_visible_only(self):
        r = self.client.get(reverse("catalog:list"))
        self.assertContains(r, "Wool Coat")
        self.assertContains(r, "Leather Boot")
        self.assertNotContains(r, "Secret")

    def test_sold_out_badge(self):
        r = self.client.get(reverse("catalog:list"))
        self.assertContains(r, "Sold out")  # Gone Tote only

    def test_category_filter(self):
        r = self.client.get(self.shoes.get_absolute_url())
        self.assertContains(r, "Leather Boot")
        self.assertNotContains(r, "Wool Coat")

    def test_unknown_or_inactive_category_404(self):
        self.shoes.is_active = False
        self.shoes.save()
        self.assertEqual(self.client.get(self.shoes.get_absolute_url()).status_code, 404)

    def test_size_filter(self):
        r = self.client.get(reverse("catalog:list") + "?size=42")
        self.assertContains(r, "Leather Boot")
        self.assertNotContains(r, "Wool Coat")

    def test_sort_by_price(self):
        r = self.client.get(reverse("catalog:list") + "?sort=price_asc")
        names = [p.name for p in r.context["page"]]
        self.assertEqual(names, ["Gone Tote", "Leather Boot", "Wool Coat"])
        r = self.client.get(reverse("catalog:list") + "?sort=price_desc")
        self.assertEqual([p.name for p in r.context["page"]][0], "Wool Coat")

    def test_pagination(self):
        for i in range(15):
            make_product(f"Extra {i}", 100 + i, self.coats)
        r = self.client.get(reverse("catalog:list"))
        self.assertEqual(len(r.context["page"]), 12)
        r2 = self.client.get(reverse("catalog:list") + "?page=2")
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(self.client.get(reverse("catalog:list") + "?page=abc").status_code, 200)

    def test_search(self):
        r = self.client.get(reverse("catalog:search") + "?q=boot")
        self.assertContains(r, "Leather Boot")
        self.assertNotContains(r, "Wool Coat")
        self.assertContains(self.client.get(reverse("catalog:search") + "?q=zzzz"), "Nothing matched")
        self.assertEqual(self.client.get(reverse("catalog:search") + "?q=").status_code, 200)

    def test_search_does_not_leak_hidden(self):
        self.assertNotContains(self.client.get(reverse("catalog:search") + "?q=secret"), "Secret</p>")

    def test_detail(self):
        r = self.client.get(self.coat.get_absolute_url())
        self.assertContains(r, "Wool Coat")
        self.assertContains(r, 'id="variants-data"')
        self.assertContains(r, "application/ld+json")
        self.assertContains(r, "₹9,000")

    def test_detail_hidden_is_404(self):
        self.assertEqual(self.client.get(self.hidden.get_absolute_url()).status_code, 404)

    def test_ld_json_cannot_break_out_of_script(self):
        evil = make_product("</script><b>x", 100, self.coats, description="</script><script>alert(1)</script>")
        r = self.client.get(evil.get_absolute_url())
        self.assertNotContains(r, "<script>alert(1)</script>")

    def test_slug_unique_for_duplicate_names(self):
        a = Product.objects.create(category=self.coats, name="Same", price=1)
        b = Product.objects.create(category=self.coats, name="Same", price=1)
        self.assertNotEqual(a.slug, b.slug)

    def test_home_renders_with_featured(self):
        self.coat.is_featured = True
        self.coat.save()
        r = self.client.get(reverse("core:home"))
        self.assertContains(r, "Wool Coat")
