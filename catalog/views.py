import json
from urllib.parse import urlencode

from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, render

from .models import Category, Product, Variant

PAGE_SIZE = 12
SIZE_ORDER = ["XS", "S", "M", "L", "XL", "XXL", "One Size"]


def size_sort_key(size):
    if size in SIZE_ORDER:
        return (1, SIZE_ORDER.index(size), "")
    try:
        return (0, float(size), "")
    except ValueError:
        return (2, 0, size)


def apply_sort(qs, sort):
    return {
        "price_asc": qs.order_by("price", "id"),
        "price_desc": qs.order_by("-price", "-id"),
        "new": qs.order_by("-created_at", "-id"),
    }.get(sort, qs.order_by("-is_featured", "-created_at", "-id"))


def listing(request, slug=None):
    category = get_object_or_404(Category, slug=slug, is_active=True) if slug else None
    qs = Product.objects.storefront()
    if category:
        qs = qs.filter(category=category)

    sizes = sorted(
        set(Variant.objects.filter(product__in=qs).values_list("size", flat=True)),
        key=size_sort_key,
    )
    size = request.GET.get("size", "")
    if size:
        qs = qs.filter(variants__size=size).distinct()
    sort = request.GET.get("sort", "")
    qs = apply_sort(qs, sort)

    page = Paginator(qs, PAGE_SIZE).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(
        request,
        "catalog/list.html",
        {
            "category": category,
            "all_categories": Category.objects.filter(is_active=True),
            "page": page,
            "sizes": sizes,
            "current_size": size,
            "current_sort": sort,
            "querystring": params.urlencode(),
            "title": category.name if category else ("New Arrivals" if sort == "new" else "All Products"),
        },
    )


def detail(request, slug):
    product = get_object_or_404(
        Product.objects.filter(is_active=True, category__is_active=True)
        .select_related("category")
        .prefetch_related("images", "variants"),
        slug=slug,
    )
    variants = [
        {"id": v.id, "size": v.size, "color": v.color_name, "hex": v.color_hex, "stock": v.stock}
        for v in product.variants.all()
    ]
    images = list(product.images.all())
    ld = {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": product.name,
        "description": product.description or product.name,
        "sku": product.sku or str(product.pk),
        "image": [i.url for i in images][:4],
        "offers": {
            "@type": "Offer",
            "priceCurrency": "INR",
            "price": f"{product.price:.2f}",
            "availability": "https://schema.org/InStock" if any(v["stock"] > 0 for v in variants) else "https://schema.org/OutOfStock",
            "url": request.build_absolute_uri(product.get_absolute_url()),
        },
    }
    # "<" is escaped so the JSON can never close the surrounding <script> tag.
    ld_json = json.dumps(ld).replace("<", "\\u003c")
    related = (
        Product.objects.storefront().filter(category=product.category).exclude(pk=product.pk).order_by("-is_featured", "-id")[:4]
    )
    return render(
        request,
        "catalog/detail.html",
        {
            "product": product,
            "images": images,
            "variants_json": variants,
            "ld_json": ld_json,
            "related": related,
        },
    )


def search(request):
    q = request.GET.get("q", "").strip()
    results = Product.objects.none()
    if q:
        results = (
            Product.objects.storefront()
            .filter(
                Q(name__icontains=q)
                | Q(subcategory__icontains=q)
                | Q(category__name__icontains=q)
                | Q(description__icontains=q)
            )
            .order_by("-is_featured", "-id")
        )
    page = Paginator(results, PAGE_SIZE).get_page(request.GET.get("page"))
    return render(request, "catalog/search.html", {"q": q, "page": page, "querystring": urlencode({"q": q})})
