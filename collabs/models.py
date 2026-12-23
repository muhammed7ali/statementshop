import os

from django.core.files.base import ContentFile
from django.db import models
from django.templatetags.static import static
from django.urls import reverse

from . import imaging


def _asset_url(uploaded, demo_path):
    """Uploaded file if there is one, otherwise the bundled demo asset, otherwise nothing."""
    if uploaded:
        return uploaded.url
    return static(demo_path) if demo_path else ""


class Collab(models.Model):
    """A brand-collaboration landing page, e.g. "stowers × STATEMND"."""

    slug = models.SlugField(unique=True, help_text="Used in the web address: /collab/<slug>/")
    name = models.CharField(max_length=60, help_text="Brand name as it should appear, e.g. stowers")
    byline = models.CharField(max_length=60, blank=True, default="by STATEMND")

    kicker = models.CharField("small heading above the title", max_length=80, blank=True)
    kicker_detail = models.CharField("detail next to it", max_length=80, blank=True)
    heading = models.CharField("main headline", max_length=120)
    meta_description = models.CharField("search-engine description", max_length=160, blank=True)

    backdrop_image = models.ImageField("hero background photo", upload_to="collabs/", blank=True)
    logo_image = models.ImageField("brand logo (white on transparent works best)", upload_to="collabs/", blank=True)
    demo_backdrop = models.CharField(max_length=200, blank=True, editable=False)
    demo_logo = models.CharField(max_length=200, blank=True, editable=False)

    philosophy_eyebrow = models.CharField(max_length=80, blank=True)
    philosophy_title = models.CharField(max_length=200, blank=True)
    philosophy_text = models.TextField(blank=True)
    stats = models.TextField(blank=True, help_text='One per line, as "value | label" — e.g. 280–320 | Grams per sq. metre')
    editorial_image = models.ImageField("editorial photo", upload_to="collabs/", blank=True)
    demo_editorial = models.CharField(max_length=200, blank=True, editable=False)
    editorial_badge = models.CharField(max_length=40, blank=True, help_text='Round badge on the photo, e.g. "Est. 2024"')

    archive_eyebrow = models.CharField(max_length=80, blank=True, default="Catalogue")
    archive_title = models.CharField(max_length=120, blank=True, default="The Collection")

    is_active = models.BooleanField(default=True)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "name"]
        verbose_name = "collaboration page"

    def get_absolute_url(self):
        return reverse("collabs:detail", args=[self.slug])

    @property
    def backdrop_url(self):
        return _asset_url(self.backdrop_image, self.demo_backdrop)

    @property
    def logo_url(self):
        return _asset_url(self.logo_image, self.demo_logo)

    @property
    def editorial_url(self):
        return _asset_url(self.editorial_image, self.demo_editorial)

    @property
    def stat_list(self):
        out = []
        for line in self.stats.splitlines():
            value, _, label = line.partition("|")
            if value.strip():
                out.append({"value": value.strip(), "label": label.strip()})
        return out[:4]

    def __str__(self):
        return self.name


class RailItem(models.Model):
    """One product hanging on a collaboration's rail."""

    collab = models.ForeignKey(Collab, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("catalog.Product", on_delete=models.CASCADE, related_name="rail_items")

    hang_image = models.ImageField(
        "hanging photo", upload_to="collabs/rail/%Y/%m/", blank=True,
        help_text="The garment on its hanger. A normal studio photo on a plain white/light background is fine — "
                  "the background is removed automatically.",
    )
    auto_cutout = models.BooleanField(
        "remove the photo background automatically", default=True,
        help_text="Untick if you are uploading an image that is already transparent, or a white garment on white.",
    )
    demo_hang = models.CharField(max_length=200, blank=True, editable=False)
    front_image = models.ImageField("front view (optional)", upload_to="collabs/rail/%Y/%m/", blank=True)
    back_image = models.ImageField("back view (optional)", upload_to="collabs/rail/%Y/%m/", blank=True)

    badge = models.CharField(max_length=30, blank=True, help_text='Small label, e.g. "Archival" or "New palette"')
    tagline = models.CharField(max_length=120, blank=True, help_text='e.g. "280 GSM mineral-cured jersey"')
    tags = models.CharField(max_length=120, blank=True, help_text="Comma-separated filter words, e.g. heavyweight, boxy")
    specs = models.TextField(blank=True, help_text='Up to 4 lines, as "Label: Value" — e.g. Weight: 280 GSM')
    blurb = models.TextField("short description", blank=True, help_text="Leave empty to use the product's own description.")

    position = models.PositiveSmallIntegerField(default=0, help_text="Lower numbers hang further left.")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["position", "id"]
        constraints = [models.UniqueConstraint(fields=["collab", "product"], name="one_rail_slot_per_product")]

    # ---- background removal on upload -------------------------------------------------
    def save(self, *args, **kwargs):
        field = self.hang_image
        if self.auto_cutout and field and not field._committed:
            data = imaging.cutout_to_webp(field.file)
            if data:
                name = os.path.splitext(os.path.basename(field.name))[0] + ".webp"
                field.save(name, ContentFile(data), save=False)
        super().save(*args, **kwargs)

    # ---- image helpers -----------------------------------------------------------------
    @property
    def hang_url(self):
        return _asset_url(self.hang_image, self.demo_hang) or self.product.main_image_url

    @property
    def front_url(self):
        return self.front_image.url if self.front_image else ""

    @property
    def back_url(self):
        return self.back_image.url if self.back_image else ""

    @property
    def tag_list(self):
        return [t.strip().lower() for t in self.tags.split(",") if t.strip()]

    @property
    def spec_pairs(self):
        out = []
        for line in self.specs.splitlines():
            label, _, value = line.partition(":")
            if label.strip() and value.strip():
                out.append({"label": label.strip(), "value": value.strip()})
        return out[:4]

    def __str__(self):
        return f"{self.collab.name}: {self.product.name}"
