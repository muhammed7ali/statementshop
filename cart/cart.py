from decimal import Decimal

from catalog.models import Variant

SESSION_KEY = "cart"
MAX_PER_LINE = 10


class CartError(Exception):
    pass


class Cart:
    """Session-backed cart: {variant_id: quantity}. Prices always come from the database."""

    def __init__(self, request):
        self.session = request.session
        self.data = {str(k): int(v) for k, v in self.session.get(SESSION_KEY, {}).items()}
        self._lines = None

    # ---- persistence -------------------------------------------------------
    def _save(self):
        self.session[SESSION_KEY] = self.data
        self.session.modified = True
        self._lines = None

    def clear(self):
        self.data = {}
        self._save()

    # ---- mutations ---------------------------------------------------------
    def _get_variant(self, variant_id):
        try:
            return Variant.objects.select_related("product").get(
                pk=variant_id, product__is_active=True, product__category__is_active=True
            )
        except (Variant.DoesNotExist, ValueError, TypeError):
            raise CartError("That item is no longer available.")

    def add(self, variant_id, qty=1):
        variant = self._get_variant(variant_id)
        current = self.data.get(str(variant.pk), 0)
        wanted = current + qty
        if variant.stock <= 0:
            raise CartError("Sorry, that size is sold out.")
        if wanted > variant.stock:
            raise CartError(f"Only {variant.stock} left in stock for that size.")
        self.data[str(variant.pk)] = min(wanted, MAX_PER_LINE)
        self._save()

    def set_quantity(self, variant_id, qty):
        if qty <= 0:
            return self.remove(variant_id)
        variant = self._get_variant(variant_id)
        if qty > variant.stock:
            raise CartError(f"Only {variant.stock} left in stock for that size.")
        self.data[str(variant.pk)] = min(qty, MAX_PER_LINE)
        self._save()

    def remove(self, variant_id):
        self.data.pop(str(variant_id), None)
        self._save()

    # ---- reading -----------------------------------------------------------
    @property
    def count(self):
        return sum(self.data.values())

    def lines(self):
        """List of dicts with variant, product, quantity, unit_price, line_total, image_url, stock."""
        if self._lines is not None:
            return self._lines
        ids = [int(i) for i in self.data]
        variants = (
            Variant.objects.filter(pk__in=ids, product__is_active=True)
            .select_related("product")
            .prefetch_related("product__images")
        )
        by_id = {v.pk: v for v in variants}
        lines, dropped = [], False
        for key, qty in self.data.items():
            v = by_id.get(int(key))
            if not v:
                dropped = True
                continue
            qty = min(qty, v.stock) if v.stock else 0
            if qty <= 0:
                dropped = True
                continue
            lines.append(
                {
                    "variant": v,
                    "product": v.product,
                    "quantity": qty,
                    "unit_price": v.product.price,
                    "line_total": v.product.price * qty,
                    "image_url": v.product.main_image_url,
                    "stock": v.stock,
                }
            )
        self._lines = lines
        if dropped or any(l["quantity"] != self.data.get(str(l["variant"].pk)) for l in lines):
            # Keep the session in sync with reality (sold-out / hidden items).
            self.data = {str(l["variant"].pk): l["quantity"] for l in lines}
            self.session[SESSION_KEY] = self.data
            self.session.modified = True
        return lines

    @property
    def subtotal(self):
        return sum((l["line_total"] for l in self.lines()), Decimal("0"))
