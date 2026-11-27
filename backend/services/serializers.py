
from rest_framework import serializers

from .models import ServiceCategory, Service


class ServiceCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ServiceCategory

        fields = [
            "id",
            "name",
            "slug",
            "description",
            "is_active",
            "created_at",
            "updated_at",
        ]

        read_only_fields = fields


class ServiceSerializer(serializers.ModelSerializer):
    category = ServiceCategorySerializer(read_only=True)

    class Meta:
        model = Service

        fields = [
            "id",
            "category",
            "name",
            "slug",
            "description",
            "base_price",
            "estimated_duration_minutes",
            "is_active",
            "created_at",
            "updated_at",
        ]

        read_only_fields = fields
