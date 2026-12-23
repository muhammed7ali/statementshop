import re

from django import forms
from django.forms import inlineformset_factory

from catalog.models import Category, Product, ProductImage, Variant

FIELD = "sm-input"
MAX_IMAGE_BYTES = 5 * 1024 * 1024


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["name", "category", "subcategory", "price", "sku", "description", "details", "is_featured", "is_active"]
        widgets = {
            "name": forms.TextInput(attrs={"class": FIELD}),
            "category": forms.Select(attrs={"class": FIELD}),
            "subcategory": forms.TextInput(attrs={"class": FIELD, "placeholder": "e.g. Coats, Boots, Rings"}),
            "price": forms.NumberInput(attrs={"class": FIELD, "step": "0.01", "min": "0"}),
            "sku": forms.TextInput(attrs={"class": FIELD}),
            "description": forms.Textarea(attrs={"class": FIELD, "rows": 3}),
            "details": forms.Textarea(attrs={"class": FIELD, "rows": 4, "placeholder": "100% Merino wool\nFine gauge\nRibbed hem and cuff"}),
        }
        labels = {"price": "Price (₹, inclusive of taxes)"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.all()

    def clean_price(self):
        price = self.cleaned_data["price"]
        if price <= 0:
            raise forms.ValidationError("Price must be greater than zero.")
        return price


class VariantForm(forms.ModelForm):
    class Meta:
        model = Variant
        fields = ["size", "color_name", "color_hex", "stock"]
        widgets = {
            "size": forms.TextInput(attrs={"class": FIELD, "placeholder": "M, 42, One Size"}),
            "color_name": forms.TextInput(attrs={"class": FIELD, "placeholder": "Charcoal (optional)"}),
            "color_hex": forms.TextInput(attrs={"type": "color", "class": "w-10 h-10 border border-outline-variant"}),
            "stock": forms.NumberInput(attrs={"class": FIELD, "min": "0"}),
        }

    def clean_size(self):
        return self.cleaned_data["size"].strip()

    def clean_color_hex(self):
        value = self.cleaned_data.get("color_hex") or "#1a1a1a"
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
            raise forms.ValidationError("Invalid colour.")
        return value


VariantFormSet = inlineformset_factory(
    Product, Variant, form=VariantForm, extra=0, can_delete=True, min_num=1, validate_min=True
)


class ImageOrderForm(forms.ModelForm):
    class Meta:
        model = ProductImage
        fields = ["position"]
        widgets = {"position": forms.NumberInput(attrs={"class": FIELD, "min": "1"})}
        labels = {"position": "Order"}


ImageFormSet = inlineformset_factory(Product, ProductImage, form=ImageOrderForm, extra=0, can_delete=True)


def validate_new_images(files):
    """Returns (valid_files, errors). Uses Django's ImageField so Pillow actually inspects each file."""
    checker = forms.ImageField()
    good, errors = [], []
    for f in files:
        if f.size > MAX_IMAGE_BYTES:
            errors.append(f"{f.name}: larger than 5 MB.")
            continue
        try:
            checker.clean(f)
        except forms.ValidationError:
            errors.append(f"{f.name}: not a valid image.")
            continue
        f.seek(0)
        good.append(f)
    return good, errors
