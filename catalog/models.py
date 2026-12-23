from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Exists, OuterRef
from django.urls import reverse
from django.utils.text import slugify


def unique_slug(model, base, instance_pk=None, max_length=190):
    base = slugify(base)[:max_length] or "item"
    slug, n = base, 2
    qs = model.objects.all()
    if instance_pk:
        qs = qs.exclude(pk=instance_pk)
    while qs.filter(slug=slug).exists():
        suffix = f"-{n}"
        slug = f"{base[: max_length - len(suffix)]}{suffix}"
        n += 1
    return slug


class Category(models.Model):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=100, unique=True, blank=True)
    position = models.PositiveSmallIntegerField(default=0, help_text="Lower numbers appear first.")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["position", "name"]
        verbose_name_plural = "categories"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(Category, self.name, self.pk, 100)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("catalog:category", args=[self.slug])

    def __str__(self):
        return self.name


class ProductQuerySet(models.QuerySet):
    def storefront(self):
        """Products visible to customers, with an `available` flag (any size in stock)."""
        in_stock = Variant.objects.filter(product=OuterRef("pk"), stock__gt=0)
        return (
            self.filter(is_active=True, category__is_active=True)
            .select_related("category")
            .prefetch_related("images")
            .annotate(available=Exists(in_stock))
        )


class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    subcategory = models.CharField(max_length=80, blank=True)
    price = models.DecimalField("price (₹)", max_digits=10, decimal_places=2)
    description = models.TextField(blank=True)
    details = models.TextField(blank=True, help_text="One detail per line, e.g. '100% wool'. Shown as a bullet list.")
    sku = models.CharField("SKU", max_length=40, blank=True)
    is_featured = models.BooleanField("feature on homepage", default=False)
    is_active = models.BooleanField("visible in shop", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ProductQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at", "-id"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(Product, self.name, self.pk, 200)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("catalog:detail", args=[self.slug])

    @property
    def detail_lines(self):
        return [line.strip() for line in self.details.splitlines() if line.strip()]

    @property
    def main_image_url(self):
        images = list(self.images.all())
        return images[0].url if images else ""

    @property
    def total_stock(self):
        return sum(v.stock for v in self.variants.all())

    def __str__(self):
        return self.name


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="products/%Y/%m/", blank=True)
    external_url = models.URLField("external image URL", blank=True, help_text="Only for demo/placeholder images.")
    position = models.PositiveSmallIntegerField(default=1, help_text="1 = main image.")

    class Meta:
        ordering = ["position", "id"]

    @property
    def url(self):
        if self.image:
            return self.image.url
        return self.external_url

    def clean(self):
        if not self.image and not self.external_url:
            raise ValidationError("Upload an image (or provide an external URL).")

    def __str__(self):
        return f"{self.product.name} — image {self.position}"


class Variant(models.Model):
    """One purchasable combination of size (+ optional colour) with its own stock."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    size = models.CharField(max_length=30, default="One Size")
    color_name = models.CharField(max_length=50, blank=True)
    color_hex = models.CharField(max_length=7, blank=True, default="#1a1a1a")
    stock = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["product", "size", "color_name"], name="unique_variant_per_product")
        ]

    @property
    def label(self):
        return f"{self.color_name} / {self.size}" if self.color_name else self.size

    def __str__(self):
        return f"{self.product.name} — {self.label}"
