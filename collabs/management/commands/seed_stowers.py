"""
Load the demo "stowers × STATEMND" collaboration: 1 page + 6 real products on the rail.

The three colourways marked DEMO were recoloured from the supplied photos purely so the
rail looks full; replace every photo with the brand's real product shots in the admin.
Copy such as "100% organic combed cotton" came from the design mock-up — confirm it with the
brand before launch. Safe to re-run; use --reset to rebuild.
"""
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from catalog.models import Category, Product, ProductImage, Variant
from collabs.models import Collab, RailItem

USD_TO_INR = 83

TEES = [
    # sku, name, colour, hex, asset, usd, gsm, fit, tags, badge
    ("STW-001", "Deep Wave Tee", "Deep Navy", "#2c4166", "navy", 145, 280, "Oversized", "heavyweight", "Archival"),
    ("STW-002", "Mist Washed Boxy Tee", "Pale Sage", "#a8c2a2", "sage", 130, 300, "Boxy", "boxy, heavyweight", "New palette"),
    ("STW-003", "Abyssal Washed Tee", "Washed Obsidian", "#2a2a2a", "black", 150, 290, "Oversized", "heavyweight", ""),
    ("STW-004", "Salt Spray Tee", "Sand Dune", "#cfc8bd", "sand", 135, 280, "Boxy", "boxy", "Demo colourway"),
    ("STW-005", "Maritime Heavyweight Tee", "Micro Navy", "#5e7e99", "micro", 140, 310, "Oversized", "heavyweight", "Demo colourway"),
    ("STW-006", "Overcast Heavyweight Tee", "Slate Charcoal", "#5a5755", "slate", 140, 290, "Oversized", "heavyweight", "Demo colourway"),
]
SIZES = [("S", 6), ("M", 10), ("L", 8), ("XL", 4)]


class Command(BaseCommand):
    help = "Seed the demo stowers collaboration page and its six products."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete the demo collab and its STW-* products first.")

    @transaction.atomic
    def handle(self, *args, **opts):
        if opts["reset"]:
            Collab.objects.filter(slug="stowers").delete()
            Product.objects.filter(sku__startswith="STW-").delete()

        category, _ = Category.objects.get_or_create(name="T-Shirts", defaults={"position": 20})
        collab, created = Collab.objects.get_or_create(
            slug="stowers",
            defaults=dict(
                name="stowers",
                byline="by STATEMND",
                kicker="Archival Capsule 01",
                kicker_detail="Heavyweight organic jersey",
                heading="Layers that hang right.",
                meta_description="The stowers × STATEMND capsule: heavyweight tees cut to hang cleanly from collar to hem.",
                demo_backdrop="stowers/ocean.webp",
                demo_logo="stowers/logo-script.png",
                demo_editorial="stowers/editorial.webp",
                philosophy_eyebrow="stowers atelier philosophy",
                philosophy_title="A tee isn't an afterthought. It's the foundation of modern luxury.",
                philosophy_text=(
                    "Born at the intersection of oceanic serenity and brutalist architecture, the stowers capsule treats the "
                    "heavyweight tee with bespoke tailoring gravity. Each drop uses pre-shrunk, water-cured cotton designed to "
                    "hang cleanly from collar to hemline without cling or distortion."
                ),
                stats="280–320 | Grams per sq. metre\n100% | Organic combed cotton\n0% | Synthetic blends",
                editorial_badge="Est. 2024",
                archive_eyebrow="Catalogue exposition",
                archive_title="The Complete T-Shirt Archive",
                position=0,
            ),
        )

        made = 0
        for pos, (sku, name, colour, hexc, asset, usd, gsm, fit, tags, badge) in enumerate(TEES):
            product = Product.objects.filter(sku=sku).first()
            if not product:
                product = Product.objects.create(
                    category=category,
                    name=name,
                    subcategory="Tees",
                    price=round(usd * USD_TO_INR / 100) * 100,
                    description=f"A heavyweight crewneck tee in {colour.lower()}, cut {fit.lower()} with a dropped shoulder and a ribbed collar.",
                    details=f"{gsm} GSM cotton jersey\nRibbed crew neck\nDropped shoulder, {fit.lower()} fit",
                    sku=sku,
                )
                ProductImage.objects.create(product=product, external_url=f"{settings.STATIC_URL}stowers/catalog/{asset}.jpg", position=1)
                for i, (size, stock) in enumerate(SIZES):
                    # one sold-out size on the black tee so the sold-out state can be seen
                    stock = 0 if (sku == "STW-003" and size == "XL") else stock
                    Variant.objects.create(product=product, size=size, color_name=colour, color_hex=hexc, stock=stock)
                made += 1
            RailItem.objects.get_or_create(
                collab=collab,
                product=product,
                defaults=dict(
                    demo_hang=f"stowers/hang/{asset}.webp",
                    badge=badge,
                    tagline=f"{gsm} GSM heavyweight jersey",
                    tags=tags,
                    specs=f"Weight: {gsm} GSM\nFit: {fit}\nFabric: Cotton jersey\nColour: {colour}",
                    position=pos,
                ),
            )
        self.stdout.write(self.style.SUCCESS(
            f"{'Created' if created else 'Found'} collab 'stowers' at {collab.get_absolute_url()} — {made} new products."
        ))
