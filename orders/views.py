import json
import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from cart.cart import Cart
from orders import payments
from orders.forms import CheckoutForm, UpiReferenceForm
from orders.models import Order
from orders.pricing import totals
from orders.services import CheckoutError, create_order, expire_stale_orders

logger = logging.getLogger(__name__)


def _initial_for(request):
    user = request.user
    if not user.is_authenticated:
        return {}
    initial = {"email": user.email, "full_name": user.get_full_name(), "phone": user.phone}
    last = user.orders.first()
    if last:
        initial.update(
            phone=last.phone,
            full_name=last.full_name,
            address_line1=last.address_line1,
            address_line2=last.address_line2,
            city=last.city,
            state=last.state,
            pincode=last.pincode,
        )
    return initial


def checkout(request):
    cart = Cart(request)
    before = dict(cart.data)
    lines = cart.lines()  # trims anything that sold out or went out of stock since it was added
    if not lines:
        messages.info(request, "Your bag is empty — add something first.")
        return redirect("catalog:list")

    methods = payments.available_methods()
    form = CheckoutForm(request.POST or None, initial=_initial_for(request), methods=methods)
    if request.method == "POST" and not methods:
        messages.error(request, "Payments aren't set up yet. Please contact the shop.")
    elif request.method == "POST" and form.is_valid() and cart.data != before:
        # Availability changed while the customer was filling in the form: never charge for
        # something different from what they confirmed. Show the updated bag and ask again.
        messages.info(request, "Some items in your bag changed availability, so we updated it. Please review and confirm.")
        return redirect("orders:checkout")
    elif request.method == "POST" and form.is_valid():
        expire_stale_orders()  # opportunistic housekeeping: returns stock from abandoned orders
        try:
            order = create_order(cart=cart, data=form.cleaned_data, user=request.user)
        except CheckoutError as exc:
            for message in exc.messages:
                messages.error(request, message)
            return redirect("orders:checkout")
        cart.clear()
        return redirect("orders:pay", public_id=order.public_id)

    subtotal, shipping, total = totals(cart.subtotal)
    return render(
        request,
        "orders/checkout.html",
        {"form": form, "lines": lines, "subtotal": subtotal, "shipping": shipping, "total": total, "has_methods": bool(methods)},
    )


def pay(request, public_id):
    order = get_object_or_404(Order, public_id=public_id)
    if order.status != Order.Status.PENDING:
        return redirect("orders:confirmation", public_id=order.public_id)

    ctx = {"order": order, "can_switch_to_upi": False, "expiry_hours": settings.PENDING_ORDER_EXPIRY_HOURS}
    if order.payment_method == Order.PaymentMethod.RAZORPAY:
        try:
            ctx["rzp_config"] = {
                "key": settings.RAZORPAY_KEY_ID,
                "amount": order.amount_paise,
                "order_id": payments.ensure_razorpay_order(order),
                "name": settings.SHOP_NAME,
                "description": f"Order {order.number}",
                "prefill": {"name": order.full_name, "email": order.email, "contact": order.phone},
                "verify_url": reverse("orders:razorpay_verify"),
            }
        except Exception:
            logger.exception("Razorpay order creation failed for %s", order.number)
            ctx["razorpay_error"] = True
        ctx["can_switch_to_upi"] = payments.upi_enabled()
    else:
        ctx["upi_qr"] = payments.upi_qr_svg(order)
        ctx["upi_uri"] = payments.upi_uri(order)
        ctx["upi_vpa"] = settings.UPI_VPA
        ctx["upi_form"] = UpiReferenceForm(initial={"reference": order.upi_reference})
    return render(request, "orders/pay.html", ctx)


@require_POST
def switch_to_upi(request, public_id):
    order = get_object_or_404(Order, public_id=public_id, status=Order.Status.PENDING)
    if payments.upi_enabled():
        order.payment_method = Order.PaymentMethod.UPI
        order.save(update_fields=["payment_method", "updated_at"])
    return redirect("orders:pay", public_id=order.public_id)


@require_POST
def upi_reference(request, public_id):
    order = get_object_or_404(Order, public_id=public_id, status=Order.Status.PENDING, payment_method=Order.PaymentMethod.UPI)
    form = UpiReferenceForm(request.POST)
    if form.is_valid():
        order.upi_reference = form.cleaned_data["reference"]
        order.save(update_fields=["upi_reference", "updated_at"])
        messages.success(request, "Thanks! We'll confirm your payment shortly and email you.")
        return redirect("orders:confirmation", public_id=order.public_id)
    messages.error(request, " ".join(form.errors.get("reference", ["Invalid reference."])))
    return redirect("orders:pay", public_id=order.public_id)


def confirmation(request, public_id):
    order = get_object_or_404(Order.objects.prefetch_related("items"), public_id=public_id)
    return render(request, "orders/confirmation.html", {"order": order})


# ---- Razorpay ----------------------------------------------------------------
@require_POST
def razorpay_verify(request):
    """Browser reports a successful payment; we trust only the signature, never the client."""
    order_id = request.POST.get("razorpay_order_id", "")
    payment_id = request.POST.get("razorpay_payment_id", "")
    signature = request.POST.get("razorpay_signature", "")
    order = Order.objects.filter(razorpay_order_id=order_id).first() if order_id else None
    if not order or not payments.verify_checkout_signature(order_id, payment_id, signature):
        logger.warning("Rejected Razorpay verification for order_id=%r", order_id)
        return JsonResponse({"ok": False, "error": "Payment could not be verified."}, status=400)
    order.mark_paid(payment_id=payment_id)
    return JsonResponse({"ok": True, "redirect": order.get_absolute_url()})


@csrf_exempt
@require_POST
def razorpay_webhook(request):
    """Server-to-server confirmation from Razorpay — works even if the customer closes the tab."""
    signature = request.headers.get("X-Razorpay-Signature", "")
    if not payments.verify_webhook_signature(request.body, signature):
        return HttpResponseBadRequest("bad signature")
    try:
        event = json.loads(request.body)
    except ValueError:
        return HttpResponseBadRequest("bad json")

    if event.get("event") in ("payment.captured", "order.paid"):
        payload = event.get("payload", {})
        payment = payload.get("payment", {}).get("entity", {})
        order_id = payment.get("order_id") or payload.get("order", {}).get("entity", {}).get("id", "")
        order = Order.objects.filter(razorpay_order_id=order_id).first() if order_id else None
        if order and payment.get("status") == "captured":
            if payment.get("amount") == order.amount_paise:
                order.mark_paid(payment_id=payment.get("id", ""))
            else:
                logger.error("Webhook amount mismatch for %s: %s != %s", order.number, payment.get("amount"), order.amount_paise)
                order.needs_attention = True
                order.notes = f"{order.notes}\nATTENTION: Razorpay reported a payment whose amount didn't match the order total.".strip()
                order.save(update_fields=["needs_attention", "notes", "updated_at"])
    return HttpResponse("ok")


# ---- Customer account pages ----------------------------------------------------
@login_required
def order_list(request):
    return render(request, "orders/order_list.html", {"orders": request.user.orders.prefetch_related("items")})


@login_required
def order_detail(request, number):
    order = get_object_or_404(Order.objects.prefetch_related("items"), number=number, user=request.user)
    return render(request, "orders/order_detail.html", {"order": order})
