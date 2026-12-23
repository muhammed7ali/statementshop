import logging

from django.conf import settings
from django.contrib import messages
from django.core.mail import send_mail
from django.db import connection
from django.http import HttpResponse, HttpResponseServerError
from django.shortcuts import redirect, render
from django.template import loader
from django.views.decorators.http import require_GET

from catalog.models import Category, Product
from collabs.models import Collab

from .forms import ContactForm

logger = logging.getLogger(__name__)


def home(request):
    base = Product.objects.storefront()
    featured = list(base.filter(is_featured=True).order_by("-id")[:4]) or list(base.order_by("-id")[:4])
    tiles = []
    for category in Category.objects.filter(is_active=True)[:4]:
        product = base.filter(category=category).order_by("-is_featured", "-id").first()
        if product:
            tiles.append({"category": category, "image": product.main_image_url})
    collab = Collab.objects.filter(is_active=True).first()
    return render(request, "core/home.html", {"featured": featured, "tiles": tiles, "collab": collab})


def contact(request):
    form = ContactForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if settings.SHOP_EMAIL:
            data = form.cleaned_data
            try:
                send_mail(
                    f"[{settings.SHOP_NAME}] Message from {data['name']}",
                    f"From: {data['name']} <{data['email']}>\n\n{data['message']}",
                    settings.DEFAULT_FROM_EMAIL,
                    [settings.SHOP_EMAIL],
                )
            except Exception:
                logger.exception("Contact form email failed")
                messages.error(request, "Sorry, your message could not be sent. Please try again later.")
                return redirect("core:contact")
        messages.success(request, "Thank you — we'll get back to you soon.")
        return redirect("core:contact")
    return render(request, "core/contact.html", {"form": form})


def static_page(template):
    def view(request):
        return render(request, template)

    return view


@require_GET
def robots_txt(request):
    lines = [
        "User-agent: *",
        f"Disallow: /{settings.ADMIN_URL}",
        "Disallow: /dashboard/",
        "Disallow: /cart/",
        "Disallow: /checkout/",
        "Disallow: /pay/",
        "Disallow: /account/",
        f"Sitemap: {request.build_absolute_uri('/sitemap.xml')}",
    ]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain")


@require_GET
def healthz(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return HttpResponse("ok", content_type="text/plain")


def not_found(request, exception=None):
    return render(request, "404.html", status=404)


def server_error(request):
    # Rendered without a request context so a broken database can't cause a second failure.
    return HttpResponseServerError(loader.get_template("500.html").render())
