from datetime import timedelta

from django import forms
from django.conf import settings
from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.core.cache import cache
from django.db.models import Count, Q, Sum
from django.forms import modelformset_factory
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from catalog.models import Category, Product, ProductImage, Variant
from orders.models import Order

from .decorators import staff_required
from .forms import ImageFormSet, ProductForm, VariantFormSet, validate_new_images


# ------------------------------------------------------------------ overview
@staff_required
def overview(request):
    paid = Order.objects.filter(status__in=Order.PAID_STATES)
    now = timezone.now()
    month_ago = now - timedelta(days=30)

    daily = {}
    today = timezone.localdate()
    for i in range(6, -1, -1):
        daily[today - timedelta(days=i)] = 0
    for paid_at, total in paid.filter(paid_at__gte=now - timedelta(days=8)).values_list("paid_at", "total"):
        day = timezone.localtime(paid_at).date()
        if day in daily:
            daily[day] += float(total)
    peak = max(daily.values()) or 1
    bars = [{"day": d, "total": t, "pct": max(4, round(t / peak * 100)) if t else 2} for d, t in daily.items()]

    ctx = {
        "revenue_total": paid.aggregate(s=Sum("total"))["s"] or 0,
        "revenue_30": paid.filter(paid_at__gte=month_ago).aggregate(s=Sum("total"))["s"] or 0,
        "to_ship": Order.objects.filter(status=Order.Status.PAID).count(),
        "pending": Order.objects.filter(status=Order.Status.PENDING).count(),
        "attention": Order.objects.filter(needs_attention=True).exclude(status=Order.Status.CANCELLED).count(),
        "product_count": Product.objects.count(),
        "bars": bars,
        "low_stock": Variant.objects.filter(stock__lte=settings.LOW_STOCK_THRESHOLD, product__is_active=True)
        .select_related("product")
        .order_by("stock", "product__name")[:10],
        "recent": Order.objects.all()[:8],
        "threshold": settings.LOW_STOCK_THRESHOLD,
    }
    return render(request, "dashboard/overview.html", ctx)


# ------------------------------------------------------------------ products
@staff_required
def product_list(request):
    q = request.GET.get("q", "").strip()
    qs = Product.objects.select_related("category").prefetch_related("images").annotate(stock_sum=Sum("variants__stock"))
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(sku__icontains=q) | Q(category__name__icontains=q))
    page = Paginator(qs.order_by("-created_at", "-id"), 20).get_page(request.GET.get("page"))
    return render(request, "dashboard/product_list.html", {"page": page, "q": q})


@staff_required
def product_form(request, pk=None):
    product = get_object_or_404(Product, pk=pk) if pk else None
    is_post = request.method == "POST"
    form = ProductForm(request.POST or None, instance=product)
    # A fresh Product() instance for the new-product case so the inline formsets can bind.
    holder = product or Product()
    variants = VariantFormSet(request.POST or None, instance=holder, prefix="variants")
    images = ImageFormSet(request.POST or None, instance=holder, prefix="images")
    new_files = request.FILES.getlist("new_images") if is_post else []

    if is_post and form.is_valid() and variants.is_valid() and images.is_valid():
        good_files, file_errors = validate_new_images(new_files)
        kept = [f for f in images.forms if f.instance.pk and not f.cleaned_data.get("DELETE")]
        if file_errors:
            for e in file_errors:
                messages.error(request, e)
        elif len(kept) + len(good_files) < 1:
            messages.error(request, "Add at least one product photo.")
        else:
            with transaction.atomic():
                saved = form.save()
                variants.instance = saved
                variants.save()
                images.instance = saved
                images.save()
                next_pos = (saved.images.order_by("-position").values_list("position", flat=True).first() or 0) + 1
                for offset, f in enumerate(good_files):
                    ProductImage.objects.create(product=saved, image=f, position=next_pos + offset)
            messages.success(request, f"“{saved.name}” saved.")
            return redirect("dashboard:products")
    elif is_post:
        messages.error(request, "Please fix the highlighted problems below.")

    return render(
        request,
        "dashboard/product_form.html",
        {"form": form, "variants": variants, "images": images, "product": product},
    )


@staff_required
@require_POST
def product_toggle(request, pk):
    product = get_object_or_404(Product, pk=pk)
    product.is_active = not product.is_active
    product.save(update_fields=["is_active", "updated_at"])
    messages.success(request, f"“{product.name}” is now {'visible' if product.is_active else 'hidden'}.")
    return redirect("dashboard:products")


@staff_required
@require_POST
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    name = product.name
    product.delete()
    messages.success(request, f"“{name}” was deleted. Past orders keep their details.")
    return redirect("dashboard:products")


# ------------------------------------------------------------------ orders
@staff_required
def order_list(request):
    status = request.GET.get("status", "")
    q = request.GET.get("q", "").strip()
    qs = Order.objects.annotate(item_count=Count("items"))
    if status in Order.Status.values:
        qs = qs.filter(status=status)
    elif status == "attention":
        qs = qs.filter(needs_attention=True)
    if q:
        qs = qs.filter(
            Q(number__icontains=q) | Q(full_name__icontains=q) | Q(email__icontains=q) | Q(phone__icontains=q) | Q(upi_reference__icontains=q)
        )
    page = Paginator(qs.order_by("-created_at", "-id"), 25).get_page(request.GET.get("page"))
    return render(
        request,
        "dashboard/order_list.html",
        {"page": page, "status": status, "q": q, "statuses": Order.Status.choices},
    )


@staff_required
def order_detail(request, number):
    order = get_object_or_404(Order.objects.prefetch_related("items"), number=number)
    return render(request, "dashboard/order_detail.html", {"order": order})


@staff_required
@require_POST
def order_action(request, number):
    order = get_object_or_404(Order, number=number)
    action = request.POST.get("action", "")
    ok = False
    if action == "mark_paid":
        ok = order.mark_paid(reference=request.POST.get("reference", "").strip()[:40])
        messages.success(request, "Marked as paid. The customer has been emailed.") if ok else messages.info(request, "That order was already paid.")
    elif action == "ship":
        ok = order.mark_shipped(request.POST.get("courier", "").strip()[:80], request.POST.get("tracking_number", "").strip()[:80])
        messages.success(request, "Marked as shipped. The customer has been emailed.") if ok else messages.error(request, "Only paid orders can be shipped.")
    elif action == "deliver":
        ok = order.mark_delivered()
        messages.success(request, "Marked as delivered.") if ok else messages.error(request, "Only shipped orders can be delivered.")
    elif action == "cancel":
        was_paid = order.is_paid
        ok = order.cancel(request.POST.get("reason", "").strip()[:200] or "Cancelled by staff")
        if ok:
            messages.success(request, "Order cancelled and stock returned." + (" Remember to refund the customer." if was_paid else ""))
        else:
            messages.error(request, "Shipped or delivered orders can't be cancelled.")
    elif action == "note":
        text = request.POST.get("note", "").strip()[:500]
        if text:
            order._add_note(text)
            order.save(update_fields=["notes", "updated_at"])
            messages.success(request, "Note added.")
    elif action == "clear_attention":
        order.needs_attention = False
        order.save(update_fields=["needs_attention", "updated_at"])
        messages.success(request, "Flag cleared.")
    else:
        messages.error(request, "Unknown action.")
    return redirect("dashboard:order_detail", number=order.number)


# ------------------------------------------------------------------ categories
@staff_required
def categories(request):
    FormSet = modelformset_factory(
        Category,
        fields=("name", "position", "is_active"),
        extra=1,
        can_delete=False,
        widgets={
            "name": forms.TextInput(attrs={"class": "sm-input"}),
            "position": forms.NumberInput(attrs={"class": "sm-input", "min": "0"}),
        },
    )
    qs = Category.objects.annotate(product_count=Count("products")).order_by("position", "name")
    formset = FormSet(request.POST or None, queryset=qs, prefix="cat")
    if request.method == "POST":
        if formset.is_valid():
            formset.save()
            cache.delete("nav_categories")
            messages.success(request, "Categories saved.")
            return redirect("dashboard:categories")
        messages.error(request, "Please fix the highlighted problems below.")
    return render(request, "dashboard/categories.html", {"formset": formset})
