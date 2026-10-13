"""Load the 32 demo products (placeholder photos, converted to INR). Safe to re-run."""
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from catalog.models import Category, Product, ProductImage, Variant

USD_TO_INR = 83  # demo values only — the real shop enters its own prices


class Command(BaseCommand):
    help = "Seed demo categories and products (placeholder images)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete all existing products first.")
        parser.add_argument("--clear", action="store_true", help="Delete ALL products and categories, then stop (to start with a clean shop).")

    @transaction.atomic
    def handle(self, *args, **opts):
        if opts["clear"]:
            Product.objects.all().delete()
            Category.objects.all().delete()
            self.stdout.write(self.style.SUCCESS("All products and categories removed."))
            return
        data = json.loads((Path(settings.BASE_DIR) / "data" / "products_seed.json").read_text(encoding="utf-8"))
        if opts["reset"]:
            Product.objects.all().delete()
        categories = {}
        for pos, name in enumerate(dict.fromkeys(p["category"] for p in data)):
            categories[name], _ = Category.objects.get_or_create(name=name, defaults={"position": pos})

        created = 0
        for item in data:
            if Product.objects.filter(sku=item["sku"]).exists():
                continue
            price = round(item["price"] * USD_TO_INR / 100) * 100
            product = Product.objects.create(
                category=categories[item["category"]],
                name=item["name"],
                subcategory=item["subcategory"],
                price=price,
                description=item["description"],
                details="\n".join(item["details"]),
                sku=item["sku"],
                is_featured=item["featured"],
            )
            for pos, url in enumerate(item["images"], start=1):
                ProductImage.objects.create(product=product, external_url=url, position=pos)

            colors = item["colors"] or [{"name": "", "hex": "#1a1a1a"}]
            combos = [(c, s) for c in colors for s in item["sizes"]]
            total = item["stock"]
            base, extra = divmod(total, len(combos)) if combos else (0, 0)
            for i, (color, size) in enumerate(combos):
                stock = base + (1 if i < extra else 0)
                if size in item["sold_out_sizes"] or total == 0:
                    stock = 0
                Variant.objects.create(
                    product=product,
                    size=size,
                    color_name=color["name"] if len(colors) > 1 or color["name"] else "",
                    color_hex=color["hex"],
                    stock=stock,
                )
            created += 1
        self.stdout.write(self.style.SUCCESS(f"Seeded {created} new products ({Product.objects.count()} total)."))
