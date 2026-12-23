from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
    path("checkout/", views.checkout, name="checkout"),
    path("pay/<uuid:public_id>/", views.pay, name="pay"),
    path("pay/<uuid:public_id>/switch-to-upi/", views.switch_to_upi, name="switch_to_upi"),
    path("pay/<uuid:public_id>/upi-reference/", views.upi_reference, name="upi_reference"),
    path("order/<uuid:public_id>/", views.confirmation, name="confirmation"),
    path("payments/razorpay/verify/", views.razorpay_verify, name="razorpay_verify"),
    path("payments/razorpay/webhook/", views.razorpay_webhook, name="razorpay_webhook"),
    path("account/orders/", views.order_list, name="list"),
    path("account/orders/<str:number>/", views.order_detail, name="detail"),
]
