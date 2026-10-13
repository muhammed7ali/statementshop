from django.http import JsonResponse
from django.shortcuts import render
from django.template.loader import render_to_string
from django.views.decorators.http import require_GET, require_POST

from orders.pricing import shipping_for

from .cart import Cart, CartError


def _drawer_payload(request, cart, ok=True, message=""):
    lines = cart.lines()
    subtotal = cart.subtotal
    html = render_to_string(
        "cart/_drawer.html",
        {"lines": lines, "subtotal": subtotal, "shipping": shipping_for(subtotal) if lines else 0},
        request=request,
    )
    return JsonResponse({"ok": ok, "message": message, "count": cart.count, "html": html}, status=200 if ok else 400)


def _int(value, default=1):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


@require_GET
def drawer(request):
    return _drawer_payload(request, Cart(request))


@require_POST
def add(request):
    cart = Cart(request)
    try:
        cart.add(request.POST.get("variant_id"), max(1, _int(request.POST.get("quantity"), 1)))
    except CartError as exc:
        return _drawer_payload(request, cart, ok=False, message=str(exc))
    return _drawer_payload(request, cart, message="Added to your bag")


@require_POST
def update(request):
    cart = Cart(request)
    try:
        cart.set_quantity(request.POST.get("variant_id"), _int(request.POST.get("quantity"), 1))
    except CartError as exc:
        return _drawer_payload(request, cart, ok=False, message=str(exc))
    return _drawer_payload(request, cart)


@require_POST
def remove(request):
    cart = Cart(request)
    cart.remove(request.POST.get("variant_id"))
    return _drawer_payload(request, cart, message="Removed")
