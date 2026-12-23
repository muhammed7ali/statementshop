import io
import json
import os
import shutil
import tempfile
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image, ImageDraw

from catalog.models import Category, Product
from collabs import imaging
from collabs.models import Collab, RailItem
from core.testing import make_category, make_product

User = get_user_model()
TMP_MEDIA = tempfile.mkdtemp()


# ------------------------------------------------------------------ synthetic photos
def studio_photo(bg=(246, 246, 246), body=(30, 50, 100), size=(400, 520), hole=True):
    """A 'garment' (navy block with a see-through gap) on a hanger hook, on a plain background."""
    img = Image.new("RGB", size, bg)
    d = ImageDraw.Draw(img)
    d.rectangle([100, 170, 300, 450], fill=body)            # body
    d.polygon([(100, 170), (40, 250), (100, 280)], fill=body)  # left sleeve
    d.polygon([(300, 170), (360, 250), (300, 280)], fill=body)  # right sleeve
    d.rectangle([198, 40, 202, 170], fill=(120, 120, 120))  # hook wire at x=200
    if hole:
        d.rectangle([170, 190, 230, 230], fill=bg)           # neck opening: enclosed background
    return img


def as_png_upload(img, name="tee.png"):
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


class CutoutEngineTests(TestCase):
    def test_removes_background_and_crops_tight(self):
        out = imaging.cutout(studio_photo())
        self.assertIsNotNone(out)
        self.assertEqual(out.mode, "RGBA")
        w, h = out.size
        self.assertEqual(out.getpixel((2, 2))[3], 0)                 # corner is clear
        self.assertEqual(out.getpixel((w // 2, h - 60))[3], 255)     # garment is solid
        self.assertLess(h, 520 - 20)                                  # cropped, not the whole photo
        self.assertGreater(h, 420)

    def test_hook_is_horizontally_centred(self):
        out = imaging.cutout(studio_photo())
        alpha = out.getchannel("A")
        top = next(y for y in range(out.height) if any(alpha.getpixel((x, y)) > 128 for x in range(out.width)))
        xs = [x for x in range(out.width) if alpha.getpixel((x, top + 1)) > 128]
        self.assertAlmostEqual(sum(xs) / len(xs), out.width / 2, delta=3)  # the hook sits at the pivot

    def test_asymmetric_garment_still_centres_on_hook(self):
        img = studio_photo()
        ImageDraw.Draw(img).polygon([(100, 170), (20, 300), (100, 330)], fill=(30, 50, 100))  # much longer left sleeve
        out = imaging.cutout(img)
        alpha = out.getchannel("A")
        top = next(y for y in range(out.height) if any(alpha.getpixel((x, y)) > 128 for x in range(out.width)))
        xs = [x for x in range(out.width) if alpha.getpixel((x, top + 1)) > 128]
        self.assertAlmostEqual(sum(xs) / len(xs), out.width / 2, delta=3)

    def test_small_enclosed_gap_becomes_see_through(self):
        out = imaging.cutout(studio_photo(hole=True))
        # find the neck opening: it is inside the body, so after cropping it is near the upper middle
        alpha = out.getchannel("A")
        centre_x = out.width // 2
        column = [alpha.getpixel((centre_x, y)) for y in range(out.height)]
        self.assertIn(0, column[60:200], "the neck opening should be transparent")

    def test_large_light_region_is_kept(self):
        """A pale garment's body is background-coloured but must NOT be erased."""
        img = Image.new("RGB", (500, 500), (246, 246, 246))
        d = ImageDraw.Draw(img)
        d.rectangle([60, 60, 440, 440], outline=(30, 50, 100), width=12)  # dark outline, light body
        out = imaging.cutout(img)
        self.assertIsNotNone(out)
        w, h = out.size
        self.assertEqual(out.getpixel((w // 2, h // 2))[3], 255)

    def test_works_on_dark_backgrounds_too(self):
        out = imaging.cutout(studio_photo(bg=(20, 20, 24), body=(200, 190, 170)))
        self.assertIsNotNone(out)
        self.assertEqual(out.getpixel((2, 2))[3], 0)

    def test_no_light_halo_on_edges(self):
        out = imaging.cutout(studio_photo())
        w, h = out.size
        for x in range(w):
            r, g, b, a = out.getpixel((x, h // 2 + 40))
            if 0 < a < 255:
                self.assertLess(max(r, g, b), 140, "semi-transparent edge pixels must not be white-ish")

    def test_busy_background_is_left_alone(self):
        img = Image.effect_noise((400, 500), 90).convert("RGB")
        self.assertIsNone(imaging.cutout(img))

    def test_garment_same_colour_as_background_is_left_alone(self):
        img = Image.new("RGB", (300, 300), (240, 240, 240))
        ImageDraw.Draw(img).rectangle([140, 140, 160, 160], fill=(238, 238, 238))
        self.assertIsNone(imaging.cutout(img))

    def test_already_transparent_png_is_left_alone(self):
        img = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
        ImageDraw.Draw(img).rectangle([50, 50, 150, 150], fill=(10, 20, 30, 255))
        self.assertIsNone(imaging.cutout(img))

    def test_corrupt_file_never_raises(self):
        self.assertIsNone(imaging.cutout_to_webp(io.BytesIO(b"not an image")))

    def test_output_is_webp_with_alpha(self):
        buf = io.BytesIO()
        studio_photo().save(buf, "PNG")
        buf.seek(0)
        data = imaging.cutout_to_webp(buf)
        out = Image.open(io.BytesIO(data))
        self.assertEqual(out.format, "WEBP")
        self.assertIn("A", out.convert("RGBA").getbands())

    def test_large_photos_are_downscaled(self):
        out = imaging.cutout(studio_photo(size=(400, 520)).resize((3200, 4160)))
        self.assertLessEqual(out.width, imaging.OUTPUT_MAX_WIDTH)


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class RailItemModelTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.collab = Collab.objects.create(slug="stowers", name="stowers", heading="Layers")
        self.product = make_product("Tee", 1000)

    def test_upload_is_cut_out_automatically(self):
        item = RailItem.objects.create(collab=self.collab, product=self.product, hang_image=as_png_upload(studio_photo()))
        self.assertTrue(item.hang_image.name.endswith(".webp"))
        with item.hang_image.open("rb") as fh:
            img = Image.open(fh).convert("RGBA")
        self.assertEqual(img.getpixel((2, 2))[3], 0)

    def test_opt_out_keeps_the_original(self):
        item = RailItem.objects.create(collab=self.collab, product=self.product, hang_image=as_png_upload(studio_photo()), auto_cutout=False)
        self.assertTrue(item.hang_image.name.endswith(".png"))

    def test_unprocessable_photo_is_kept_as_uploaded(self):
        noisy = Image.effect_noise((300, 300), 90).convert("RGB")
        item = RailItem.objects.create(collab=self.collab, product=self.product, hang_image=as_png_upload(noisy, "busy.png"))
        self.assertTrue(item.hang_image.name.endswith(".png"))

    def test_resaving_does_not_reprocess(self):
        item = RailItem.objects.create(collab=self.collab, product=self.product, hang_image=as_png_upload(studio_photo()))
        name = item.hang_image.name
        item.badge = "New"
        item.save()
        item.refresh_from_db()
        self.assertEqual(item.hang_image.name, name)

    def test_image_fallbacks(self):
        item = RailItem.objects.create(collab=self.collab, product=self.product)
        self.assertEqual(item.hang_url, self.product.main_image_url)      # falls back to the product photo
        item.demo_hang = "stowers/hang/navy.webp"
        self.assertTrue(item.hang_url.endswith("stowers/hang/navy.webp"))
        self.assertEqual((item.front_url, item.back_url), ("", ""))

    def test_text_field_parsing(self):
        item = RailItem(collab=self.collab, product=self.product,
                        tags=" Heavyweight, BOXY ,, ", specs="Weight: 280 GSM\nbad line\nFit: Boxy\nA: 1\nB: 2\nC: 3")
        self.assertEqual(item.tag_list, ["heavyweight", "boxy"])
        self.assertEqual(len(item.spec_pairs), 4)                           # capped at four
        self.assertEqual(item.spec_pairs[0], {"label": "Weight", "value": "280 GSM"})
        self.collab.stats = "280–320 | Grams\n\n100% | Cotton\nno-label"
        self.assertEqual(self.collab.stat_list, [
            {"value": "280–320", "label": "Grams"}, {"value": "100%", "label": "Cotton"}, {"value": "no-label", "label": ""}])

    def test_one_slot_per_product(self):
        RailItem.objects.create(collab=self.collab, product=self.product)
        with self.assertRaises(IntegrityError), transaction.atomic():
            RailItem.objects.create(collab=self.collab, product=self.product)


class CollabPageTests(TestCase):
    def setUp(self):
        self.collab = Collab.objects.create(
            slug="stowers", name="stowers", heading="Layers that hang right.", kicker="Capsule 01",
            philosophy_title="A tee isn't an afterthought.", stats="280 | GSM", demo_backdrop="stowers/ocean.webp")
        self.cat = make_category("T-Shirts")
        self.tees = []
        for n, (name, tags) in enumerate([("Navy Tee", "heavyweight"), ("Sage Tee", "boxy, heavyweight"), ("Black Tee", "")]):
            p = make_product(name, 1000 + n * 100, self.cat, variants=(("S", "Navy", 3), ("M", "Navy", 5)))
            self.tees.append(RailItem.objects.create(collab=self.collab, product=p, position=n, tags=tags, demo_hang="stowers/hang/navy.webp"))
        self.url = self.collab.get_absolute_url()

    def data(self, r):
        return r.context["rail_data"]

    def test_renders_all_sections(self):
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        for text in ("Layers that hang right.", "Navy Tee", "Sage Tee", "Black Tee", "A tee isn&#x27;t an afterthought.", "Inspect silhouette"):
            self.assertContains(r, text)
        self.assertEqual(r.content.decode().count('class="rail-item"'), 3)

    def test_rail_order_follows_position(self):
        self.tees[0].position = 9
        self.tees[0].save()
        names = [d["name"] for d in self.data(self.client.get(self.url))]
        self.assertEqual(names, ["Sage Tee", "Black Tee", "Navy Tee"])

    def test_hidden_things_stay_off_the_rail(self):
        self.tees[0].is_active = False
        self.tees[0].save()
        self.tees[1].product.is_active = False
        self.tees[1].product.save()
        names = [d["name"] for d in self.data(self.client.get(self.url))]
        self.assertEqual(names, ["Black Tee"])
        self.cat.is_active = False
        self.cat.save()
        self.assertEqual(self.data(self.client.get(self.url)), [])

    def test_inactive_or_unknown_collab_is_404(self):
        self.assertEqual(self.client.get("/collab/nope/").status_code, 404)
        self.collab.is_active = False
        self.collab.save()
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_data_for_the_rail_is_real_shop_data(self):
        d = self.data(self.client.get(self.url))[1]
        p = self.tees[1].product
        self.assertEqual(d["price"], "₹1,100")
        self.assertEqual(d["url"], p.get_absolute_url())
        self.assertEqual({v["id"] for v in d["variants"]}, set(p.variants.values_list("pk", flat=True)))
        self.assertEqual(d["colour"], "Navy")
        self.assertFalse(d["soldOut"])
        self.assertEqual(d["views"], {"rail": self.tees[1].hang_url})

    def test_sold_out_detected_from_real_stock(self):
        self.tees[2].product.variants.update(stock=0)
        r = self.client.get(self.url)
        self.assertTrue(self.data(r)[2]["soldOut"])
        self.assertContains(r, "Sold out")

    def test_filter_tags_collected_in_order_without_duplicates(self):
        self.assertEqual(self.client.get(self.url).context["tags"], ["heavyweight", "boxy"])

    def test_empty_rail_degrades_gracefully(self):
        RailItem.objects.all().delete()
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "restocked")
        self.assertNotContains(r, 'id="rail-prev"')

    def test_owner_typed_text_cannot_break_the_page(self):
        evil = make_product("</script><script>alert(1)</script>", 500, self.cat)
        RailItem.objects.create(collab=self.collab, product=evil, position=9, demo_hang="stowers/hang/navy.webp")
        html = self.client.get(self.url).content.decode()
        self.assertNotIn("</script><script>alert(1)", html)
        self.assertNotIn("<script>alert(1)</script>", html)

    def test_query_count_is_small_and_flat(self):
        for i in range(10):
            p = make_product(f"Extra {i}", 900, self.cat)
            RailItem.objects.create(collab=self.collab, product=p, position=20 + i, demo_hang="stowers/hang/navy.webp")
        with self.assertNumQueries(6):  # does not grow with the number of garments
            self.client.get(self.url)

    def test_rail_variants_work_with_the_real_cart(self):
        d = self.data(self.client.get(self.url))[0]
        r = self.client.post(reverse("cart:add"), {"variant_id": d["variants"][1]["id"], "quantity": 1})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["count"], 1)
        self.assertIn("Navy Tee", r.json()["html"])


class SiteIntegrationTests(TestCase):
    def setUp(self):
        self.collab = Collab.objects.create(slug="stowers", name="stowers", heading="Layers that hang right.", demo_backdrop="stowers/ocean.webp")

    def test_nav_footer_and_home_teaser_link_to_the_page(self):
        r = self.client.get(reverse("core:home"))
        html = r.content.decode()
        self.assertGreaterEqual(html.count("/collab/stowers/"), 4)  # desktop nav, mobile nav, footer, teaser
        self.assertContains(r, "Explore the rail")

    def test_nothing_shown_when_collab_is_inactive(self):
        self.collab.is_active = False
        self.collab.save()
        r = self.client.get(reverse("core:home"))
        self.assertNotContains(r, "/collab/stowers/")
        self.assertNotContains(r, "Explore the rail")

    def test_in_sitemap(self):
        self.assertContains(self.client.get("/sitemap.xml"), "/collab/stowers/")

    def test_admin_pages_load_with_inline_items(self):
        admin = User.objects.create_superuser("root@x.com", "pw-Strong-123")
        self.client.force_login(admin)
        make_product("T", 1)
        self.assertEqual(self.client.get(reverse("admin:collabs_collab_changelist")).status_code, 200)
        self.assertEqual(self.client.get(reverse("admin:collabs_collab_add")).status_code, 200)
        self.assertEqual(self.client.get(reverse("admin:collabs_collab_change", args=[self.collab.pk])).status_code, 200)

    def test_owner_dashboard_links_to_collab_admin_for_superusers_only(self):
        staff = User.objects.create_user("s@x.com", "pw-Strong-123", is_staff=True)
        self.client.force_login(staff)
        self.assertNotContains(self.client.get(reverse("dashboard:overview")), "Collab pages")
        root = User.objects.create_superuser("root@x.com", "pw-Strong-123")
        self.client.force_login(root)
        self.assertContains(self.client.get(reverse("dashboard:overview")), "Collab pages")


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class SeedAndAssetsTests(TestCase):
    def test_seed_creates_a_working_page(self):
        call_command("seed_stowers", stdout=io.StringIO())
        collab = Collab.objects.get(slug="stowers")
        self.assertEqual(collab.items.count(), 6)
        self.assertEqual(Product.objects.filter(sku__startswith="STW-").count(), 6)
        r = self.client.get(collab.get_absolute_url())
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.context["rail_data"]), 6)
        sold_out_sizes = [(d["name"], v["size"]) for d in r.context["rail_data"] for v in d["variants"] if v["stock"] == 0]
        self.assertEqual(sold_out_sizes, [("Abyssal Washed Tee", "XL")])

    def test_seed_is_idempotent_and_reset_rebuilds(self):
        for _ in range(2):
            call_command("seed_stowers", stdout=io.StringIO())
        self.assertEqual((Collab.objects.count(), RailItem.objects.count(), Product.objects.count()), (1, 6, 6))
        call_command("seed_stowers", "--reset", stdout=io.StringIO())
        self.assertEqual((Collab.objects.count(), RailItem.objects.count(), Product.objects.count()), (1, 6, 6))

    def test_every_bundled_demo_asset_exists(self):
        call_command("seed_stowers", stdout=io.StringIO())
        static_root = Path(settings.BASE_DIR) / "static"
        collab = Collab.objects.get()
        paths = [collab.demo_backdrop, collab.demo_logo, collab.demo_editorial] + [i.demo_hang for i in collab.items.all()]
        paths += [pi.external_url.replace(settings.STATIC_URL, "") for p in Product.objects.all() for pi in p.images.all()]
        missing = [p for p in paths if not (static_root / p).is_file()]
        self.assertEqual(missing, [])

    def test_bundled_cutouts_are_really_transparent_and_hook_centred(self):
        static_root = Path(settings.BASE_DIR) / "static" / "stowers" / "hang"
        for f in sorted(static_root.glob("*.webp")):
            img = Image.open(f).convert("RGBA")
            self.assertEqual(img.getpixel((1, 1))[3], 0, f.name)
            alpha = img.getchannel("A")
            top = next(y for y in range(img.height) if any(alpha.getpixel((x, y)) > 128 for x in range(img.width)))
            xs = [x for x in range(img.width) if alpha.getpixel((x, top + 2)) > 128]
            self.assertAlmostEqual(sum(xs) / len(xs), img.width / 2, delta=img.width * 0.03, msg=f.name)
