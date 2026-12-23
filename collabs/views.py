from django.shortcuts import get_object_or_404, render

from core.templatetags.shop_tags import inr

from .models import Collab


def _serialize(item):
    """Everything the page's JavaScript needs about one garment. Plain data only."""
    product = item.product
    variants = [
        {"id": v.pk, "size": v.size, "color": v.color_name, "hex": v.color_hex, "stock": v.stock}
        for v in product.variants.all()
    ]
    colour = next((v["color"] for v in variants if v["color"]), "")
    views = {"rail": item.hang_url}
    if item.front_url:
        views["front"] = item.front_url
    if item.back_url:
        views["back"] = item.back_url
    return {
        "id": item.pk,
        "name": product.name,
        "colour": colour,
        "price": inr(product.price),
        "tagline": item.tagline,
        "badge": item.badge,
        "blurb": item.blurb or product.description,
        "views": views,
        "specs": item.spec_pairs,
        "details": product.detail_lines,
        "url": product.get_absolute_url(),
        "variants": variants,
        "soldOut": not any(v["stock"] > 0 for v in variants),
        "tags": item.tag_list,
    }


def detail(request, slug):
    collab = get_object_or_404(Collab, slug=slug, is_active=True)
    items = list(
        collab.items.filter(is_active=True, product__is_active=True, product__category__is_active=True)
        .select_related("product")
        .prefetch_related("product__variants", "product__images")
    )
    data = [_serialize(i) for i in items]
    tags = list(dict.fromkeys(t for d in data for t in d["tags"]))
    entries = [{"item": i, "data": d, "index": n} for n, (i, d) in enumerate(zip(items, data))]
    return render(
        request,
        "collabs/detail.html",
        {"collab": collab, "entries": entries, "rail_data": data, "tags": tags, "stats": collab.stat_list},
    )
