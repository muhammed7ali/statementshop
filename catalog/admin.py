from django.contrib import admin

from .models import Category, Product, ProductImage, Variant


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


class VariantInline(admin.TabularInline):
    model = Variant
    extra = 1


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "position", "is_active")
    list_editable = ("position", "is_active")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price", "is_featured", "is_active", "created_at")
    list_filter = ("category", "is_active", "is_featured")
    search_fields = ("name", "sku", "description")
    inlines = [ProductImageInline, VariantInline]
    actions = ["hide", "show"]

    @admin.action(description="Hide selected products from the shop")
    def hide(self, request, queryset):
        queryset.update(is_active=False)

    @admin.action(description="Show selected products in the shop")
    def show(self, request, queryset):
        queryset.update(is_active=True)
