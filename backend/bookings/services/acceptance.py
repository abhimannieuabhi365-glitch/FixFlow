
from django.db import transaction
from django.utils import timezone

from bookings.models import (
    Booking,
    BookingOffer,
    BookingStatusHistory,
)
from repairs.models import RepairRequest
from services.models import TechnicianService


@transaction.atomic
def accept_booking_offer(offer_id, technician_user):
    """
    Accept a technician offer for a booking.

    The booking row is locked first so that only one technician
    can successfully accept a particular booking.

    Args:
        offer_id: ID of the BookingOffer.
        technician_user: Authenticated Django user of the technician.

    Returns:
        A dictionary describing the acceptance result.
    """

    # Find the booking associated with this offer.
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

    # Lock the booking first. All acceptance attempts for this
    # booking must acquire this lock before proceeding.
    try:
        booking = (
            Booking.objects
            .select_for_update()
            .select_related(
                "repair_request",
                "service",
            )
            .get(pk=booking_id)
        )
    except Booking.DoesNotExist:
        return {
            "success": False,
            "message": "Booking does not exist.",
        }

    # Lock and retrieve the offer after acquiring the booking lock.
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
            "message": "You are not authorized to accept this offer.",
        }

    # Only pending or offering bookings can be accepted.
    if booking.status not in (
        Booking.Status.PENDING,
        Booking.Status.OFFERING,
    ):
        return {
            "success": False,
            "message": "This booking is no longer available.",
            "booking_status": booking.status,
        }

    # Prevent assignment if another technician has already won.
    if booking.assigned_technician_id is not None:
        return {
            "success": False,
            "message": "A technician has already been assigned.",
        }

    # The offer must still be pending.
    if offer.status != BookingOffer.Status.PENDING:
        return {
            "success": False,
            "message": "This offer is no longer pending.",
            "offer_status": offer.status,
        }

    now = timezone.now()

    # Expire an offer if its response deadline has passed.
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

    technician = offer.technician

    # Recheck technician eligibility because their status may
    # have changed after the offer was originally created.
    if (
        not technician.user.is_active
        or not technician.is_verified
        or not technician.is_available
    ):
        return {
            "success": False,
            "message": "You are currently not eligible to accept bookings.",
        }

    # Confirm that the technician's service association is
    # still verified and the service is still active.
    service_is_valid = TechnicianService.objects.filter(
        technician=technician,
        service=booking.service,
        is_verified=True,
        service__is_active=True,
    ).exists()

    if not service_is_valid:
        return {
            "success": False,
            "message": "Your verification for this service is no longer valid.",
        }

    # Accept the winning offer.
    offer.status = BookingOffer.Status.ACCEPTED
    offer.responded_at = now

    offer.save(
        update_fields=[
            "status",
            "responded_at",
        ]
    )

    # Assign the technician to the booking.
    old_status = booking.status

    booking.assigned_technician = technician
    booking.status = Booking.Status.ACCEPTED
    booking.next_matching_at = None

    booking.save(
        update_fields=[
            "assigned_technician",
            "status",
            "next_matching_at",
            "updated_at",
        ]
    )

    # Synchronize the customer-facing repair request.
    repair_request = booking.repair_request
    repair_request.status = RepairRequest.Status.ACCEPTED

    repair_request.save(
        update_fields=[
            "status",
            "updated_at",
        ]
    )

    # Withdraw all other pending offers for this booking.
    withdrawn_count = (
        BookingOffer.objects
        .filter(
            booking=booking,
            status=BookingOffer.Status.PENDING,
        )
        .exclude(pk=offer.pk)
        .update(
            status=BookingOffer.Status.WITHDRAWN,
            responded_at=now,
        )
    )

    # Record the booking status change.
    BookingStatusHistory.objects.create(
        booking=booking,
        old_status=old_status,
        new_status=Booking.Status.ACCEPTED,
        changed_by=technician_user,
        note=(
            f"Booking accepted by technician "
            f"{technician_user.username}. "
            f"{withdrawn_count} other pending offer(s) withdrawn."
        ),
    )

    return {
        "success": True,
        "message": "Booking offer accepted successfully.",
        "booking_id": booking.id,
        "offer_id": offer.id,
        "technician_id": technician.id,
        "booking_status": booking.status,
        "withdrawn_offers": withdrawn_count,
    }
