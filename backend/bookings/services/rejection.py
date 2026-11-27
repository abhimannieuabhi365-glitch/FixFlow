
from django.db import transaction
from django.utils import timezone

from bookings.models import (
    Booking,
    BookingOffer,
)


@transaction.atomic
def reject_booking_offer(offer_id, technician_user):
    """
    Reject a pending booking offer.

    The booking row is locked first to coordinate rejection
    with other acceptance or matching operations.

    Args:
        offer_id: ID of the BookingOffer.
        technician_user: Authenticated technician user.

    Returns:
        A dictionary describing the rejection result.
    """

    # Find the booking associated with the offer.
    booking_id = (
        BookingOffer.objects
        .filter(pk=offer_id)
        .values_list("booking_id", flat=True)
        .first()
    )

    if booking_id is None:
        return {
            "success": False,
            "message": "Booking offer does not exist.",
        }

    # Lock the booking before changing the offer.
    try:
        booking = (
            Booking.objects
            .select_for_update()
            .get(pk=booking_id)
        )
    except Booking.DoesNotExist:
        return {
            "success": False,
            "message": "Booking does not exist.",
        }

    # Lock and retrieve the offer.
    try:
        offer = (
            BookingOffer.objects
            .select_for_update()
            .select_related(
                "technician",
                "technician__user",
            )
            .get(pk=offer_id, booking=booking)
        )
    except BookingOffer.DoesNotExist:
        return {
            "success": False,
            "message": "Booking offer does not exist.",
        }

    # Verify that the offer belongs to the authenticated technician.
    if offer.technician.user_id != technician_user.pk:
        return {
            "success": False,
            "message": "You are not authorized to reject this offer.",
        }

    # The booking must still be available.
    if booking.status not in (
        Booking.Status.PENDING,
        Booking.Status.OFFERING,
    ):
        return {
            "success": False,
            "message": "This booking is no longer available.",
            "booking_status": booking.status,
        }

    # Only pending offers can be rejected.
    if offer.status != BookingOffer.Status.PENDING:
        return {
            "success": False,
            "message": "This offer is no longer pending.",
            "offer_status": offer.status,
        }

    now = timezone.now()

    # Expire an offer if its deadline has passed.
    if offer.expires_at <= now:
        offer.status = BookingOffer.Status.EXPIRED
        offer.responded_at = now

        offer.save(
            update_fields=[
                "status",
                "responded_at",
            ]
        )

        return {
            "success": False,
            "message": "This offer has expired.",
            "offer_status": BookingOffer.Status.EXPIRED,
        }

    # Reject the offer.
    offer.status = BookingOffer.Status.REJECTED
    offer.responded_at = now

    offer.save(
        update_fields=[
            "status",
            "responded_at",
        ]
    )

    # Check whether any other technician still has a pending offer.
    pending_offers_exist = BookingOffer.objects.filter(
        booking=booking,
        status=BookingOffer.Status.PENDING,
        expires_at__gt=now,
    ).exists()

    if not pending_offers_exist:
        # All current offers have been answered or expired.
        # Make another matching attempt eligible.
        booking.next_matching_at = now

        booking.save(
            update_fields=[
                "next_matching_at",
                "updated_at",
            ]
        )

    return {
        "success": True,
        "message": "Booking offer rejected successfully.",
        "booking_id": booking.id,
        "offer_id": offer.id,
        "offer_status": offer.status,
        "next_matching_at": booking.next_matching_at,
    }
