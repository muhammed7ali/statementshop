"""Small factories shared by the test suites."""
from catalog.models import Category, Product, ProductImage, Variant


def make_category(name="Outerwear", **kw):
    return Category.objects.get_or_create(name=name, defaults=kw)[0]


def make_product(name="Wool Coat", price=1000, category=None, variants=(("M", "Black", 5),), active=True, **kw):
    product = Product.objects.create(category=category or make_category(), name=name, price=price, is_active=active, **kw)
    ProductImage.objects.create(product=product, external_url="https://example.com/x.jpg", position=1)
    for size, color, stock in variants:
        Variant.objects.create(product=product, size=size, color_name=color, stock=stock)
    return product


CHECKOUT_DATA = {
    "email": "Buyer@Example.com",
    "phone": "98765 43210",
    "full_name": "Asha Rao",
    "address_line1": "12 MG Road",
    "address_line2": "",
    "city": "Kochi",
    "state": "Kerala",
    "pincode": "682001",
    "payment_method": "upi",
}
