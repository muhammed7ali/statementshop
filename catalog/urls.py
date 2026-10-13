from django.urls import path

from . import views

app_name = "catalog"

urlpatterns = [
    path("", views.listing, name="list"),
    path("c/<slug:slug>/", views.listing, name="category"),
    path("p/<slug:slug>/", views.detail, name="detail"),
    path("search/", views.search, name="search"),
]
