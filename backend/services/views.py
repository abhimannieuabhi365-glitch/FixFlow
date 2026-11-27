
from rest_framework import generics
from rest_framework.permissions import AllowAny

from .models import ServiceCategory, Service
from .serializers import (
    ServiceCategorySerializer,
    ServiceSerializer,
)


class ServiceCategoryListView(generics.ListAPIView):
    """
    Returns all active service categories.
    """

    serializer_class = ServiceCategorySerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return ServiceCategory.objects.filter(
            is_active=True
        ).order_by("name")


class ServiceCategoryDetailView(generics.RetrieveAPIView):
    """
    Returns details of one active service category.
    """

    serializer_class = ServiceCategorySerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return ServiceCategory.objects.filter(
            is_active=True
        )


class ServiceListView(generics.ListAPIView):
    """
    Returns all active services under active categories.
    """

    serializer_class = ServiceSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return Service.objects.filter(
            is_active=True,
            category__is_active=True,
        ).select_related("category").order_by("name")


class ServiceDetailView(generics.RetrieveAPIView):
    """
    Returns details of one active service.
    """

    serializer_class = ServiceSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return Service.objects.filter(
            is_active=True,
            category__is_active=True,
        ).select_related("category")
