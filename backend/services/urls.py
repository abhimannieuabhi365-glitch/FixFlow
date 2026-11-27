
from django.urls import path

from .views import (
    ServiceCategoryListView,
    ServiceCategoryDetailView,
    ServiceListView,
    ServiceDetailView,
)


urlpatterns = [
    # Service categories
    path(
        "categories/",
        ServiceCategoryListView.as_view(),
        name="service-category-list",
    ),
    path(
        "categories/<int:pk>/",
        ServiceCategoryDetailView.as_view(),
        name="service-category-detail",
    ),

    # Individual services
    path(
        "",
        ServiceListView.as_view(),
        name="service-list",
    ),
    path(
        "<int:pk>/",
        ServiceDetailView.as_view(),
        name="service-detail",
    ),
]
