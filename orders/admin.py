from django.contrib import admin

from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False
    readonly_fields = ("product_name", "size", "color", "unit_price", "quantity", "variant")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("number", "full_name", "total", "status", "payment_method", "needs_attention", "created_at")
    list_filter = ("status", "payment_method", "needs_attention")
    search_fields = ("number", "email", "full_name", "phone", "razorpay_payment_id", "upi_reference")
    readonly_fields = ("number", "public_id", "created_at", "updated_at", "subtotal", "shipping_cost", "total", "razorpay_order_id", "razorpay_payment_id")
    inlines = [OrderItemInline]
