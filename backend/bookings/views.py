
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from bookings.models import BookingOffer
from bookings.permissions import IsCustomer, IsTechnician
from bookings.serializers import (
    BookingOfferSerializer,
    RepairRequestCreateSerializer,
)
from bookings.services.acceptance import accept_booking_offer
from bookings.services.creation import create_customer_booking
from bookings.services.rejection import reject_booking_offer


class CustomerBookingCreateView(APIView):
    """
    Allows authenticated customers to create repair bookings.
    """

    permission_classes = [
        IsAuthenticated,
        IsCustomer,
    ]

    def post(self, request):
        serializer = RepairRequestCreateSerializer(
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        result = create_customer_booking(
            customer=request.user,
            repair_request_data=serializer.validated_data,
        )

        if not result["success"]:
            return Response(
                result,
                status=status.HTTP_400_BAD_REQUEST,
            )

        booking = result["booking"]
        repair_request = result["repair_request"]
        matching = result["matching"]

        return Response(
            {
                "success": True,
                "message": result["message"],
                "booking": {
                    "id": booking.id,
                    "status": booking.status,
                    "service": booking.service.name,
                    "repair_request": {
                        "id": repair_request.id,
                        "title": repair_request.title,
                        "city": repair_request.city,
                    },
                    "matching": {
                        "message": matching["message"],
                        "offers_created": matching["offers_created"],
                    },
                },
            },
            status=status.HTTP_201_CREATED,
        )


class TechnicianOfferListView(generics.ListAPIView):
    """
    Returns booking offers belonging to the authenticated technician.
    """

    serializer_class = BookingOfferSerializer
    permission_classes = [
        IsAuthenticated,
        IsTechnician,
    ]

    def get_queryset(self):
        return (
            BookingOffer.objects
            .filter(
                technician__user=self.request.user,
            )
            .select_related(
                "booking",
                "booking__service",
                "booking__repair_request",
                "technician",
                "technician__user",
            )
            .order_by("-offered_at")
        )


class AcceptBookingOfferView(APIView):
    """
    Allows an authenticated technician to accept their own offer.
    """

    permission_classes = [
        IsAuthenticated,
        IsTechnician,
    ]

    def post(self, request, pk):
        result = accept_booking_offer(
            offer_id=pk,
            technician_user=request.user,
        )

        if result["success"]:
            return Response(
                result,
                status=status.HTTP_200_OK,
            )

        message = result["message"].lower()

        if "does not exist" in message:
            response_status = status.HTTP_404_NOT_FOUND

        elif "not authorized" in message:
            response_status = status.HTTP_403_FORBIDDEN

        elif (
            "not eligible" in message
            or "verification" in message
        ):
            response_status = status.HTTP_403_FORBIDDEN

        else:
            response_status = status.HTTP_409_CONFLICT

        return Response(
            result,
            status=response_status,
        )


class RejectBookingOfferView(APIView):
    """
    Allows an authenticated technician to reject their own offer.
    """

    permission_classes = [
        IsAuthenticated,
        IsTechnician,
    ]

    def post(self, request, pk):
        result = reject_booking_offer(
            offer_id=pk,
            technician_user=request.user,
        )

        if result["success"]:
            return Response(
                result,
                status=status.HTTP_200_OK,
            )

        message = result["message"].lower()

        if "does not exist" in message:
            response_status = status.HTTP_404_NOT_FOUND

        elif "not authorized" in message:
            response_status = status.HTTP_403_FORBIDDEN

        else:
            response_status = status.HTTP_409_CONFLICT

        return Response(
            result,
            status=response_status,
        )
