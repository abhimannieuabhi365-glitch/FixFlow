
from rest_framework import serializers

from bookings.models import BookingOffer
from repairs.models import RepairRequest
from services.models import Service


class RepairRequestSummarySerializer(serializers.Serializer):
    """
    Limited repair information shown to a technician
    before accepting an offer.
    """

    title = serializers.CharField(read_only=True)
    description = serializers.CharField(read_only=True)
    city = serializers.CharField(read_only=True)
    postal_code = serializers.CharField(read_only=True)
    preferred_datetime = serializers.DateTimeField(read_only=True)


class BookingOfferSerializer(serializers.ModelSerializer):
    """
    Read-only representation of a technician's booking offer.
    """

    booking_id = serializers.IntegerField(
        source="booking.id",
        read_only=True,
    )

    service_name = serializers.CharField(
        source="booking.service.name",
        read_only=True,
    )

    repair_request = RepairRequestSummarySerializer(
        source="booking.repair_request",
        read_only=True,
    )

    class Meta:
        model = BookingOffer

        fields = [
            "id",
            "booking_id",
            "service_name",
            "repair_request",
            "round_number",
            "status",
            "offered_at",
            "expires_at",
            "responded_at",
        ]

        read_only_fields = fields


class RepairRequestCreateSerializer(serializers.ModelSerializer):
    """
    Validates repair details submitted by a customer.
    The booking creation service handles database creation.
    """

    service = serializers.PrimaryKeyRelatedField(
        queryset=Service.objects.filter(
            is_active=True,
            category__is_active=True,
        )
    )

    latitude = serializers.DecimalField(
        max_digits=9,
        decimal_places=6,
        min_value=-90,
        max_value=90,
        required=True,
        allow_null=False,
    )

    longitude = serializers.DecimalField(
        max_digits=9,
        decimal_places=6,
        min_value=-180,
        max_value=180,
        required=True,
        allow_null=False,
    )

    class Meta:
        model = RepairRequest

        fields = [
            "service",
            "title",
            "description",
            "address",
            "city",
            "postal_code",
            "latitude",
            "longitude",
            "preferred_datetime",
        ]

        extra_kwargs = {
            "title": {
                "required": True,
                "allow_blank": False,
            },
            "description": {
                "required": True,
                "allow_blank": False,
            },
            "address": {
                "required": True,
                "allow_blank": False,
            },
            "city": {
                "required": True,
                "allow_blank": False,
            },
            "postal_code": {
                "required": True,
                "allow_blank": False,
            },
            "preferred_datetime": {
                "required": False,
                "allow_null": True,
            },
        }
