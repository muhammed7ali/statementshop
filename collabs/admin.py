from django.contrib import admin
from django.utils.html import format_html

from .models import Collab, RailItem


class RailItemInline(admin.StackedInline):
    model = RailItem
    extra = 0
    autocomplete_fields = ["product"]
    readonly_fields = ["preview"]
    fields = (
        ("product", "position", "is_active"),
        ("hang_image", "auto_cutout", "preview"),
        ("front_image", "back_image"),
        ("badge", "tagline"),
        "tags", "specs", "blurb",
    )

    @admin.display(description="How it will look")
    def preview(self, obj):
        if not obj.pk or not obj.hang_url:
            return "Save to see a preview."
        return format_html(
            '<div style="background:#1b2a35;padding:8px;display:inline-block"><img src="{}" style="height:140px"></div>',
            obj.hang_url,
        )


@admin.register(Collab)
class CollabAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active", "position", "item_count")
    list_editable = ("is_active", "position")
    prepopulated_fields = {"slug": ("name",)}
    inlines = [RailItemInline]
    fieldsets = (
        (None, {"fields": ("name", "slug", "byline", "is_active", "position")}),
        ("Hero", {"fields": ("kicker", "kicker_detail", "heading", "backdrop_image", "logo_image", "meta_description")}),
        ("Philosophy section", {"fields": ("philosophy_eyebrow", "philosophy_title", "philosophy_text", "stats", "editorial_image", "editorial_badge")}),
        ("Catalogue section", {"fields": ("archive_eyebrow", "archive_title")}),
    )

    @admin.display(description="Garments on rail")
    def item_count(self, obj):
        return obj.items.filter(is_active=True).count()
