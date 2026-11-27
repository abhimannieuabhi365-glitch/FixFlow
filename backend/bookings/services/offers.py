
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from bookings.models import (
    Booking,
    BookingOffer,
    BookingStatusHistory,
)
from bookings.services.matching import find_eligible_technicians


# Matching configuration
MAX_SEARCH_RADIUS_KM = 30
SEARCH_RADIUS_INCREMENT_KM = 10
MAX_TECHNICIANS_PER_ROUND = 10

# If no technicians qualify, retry after five minutes.
EMPTY_ROUND_RETRY_MINUTES = 5

# Each technician gets five minutes to respond.
OFFER_RESPONSE_MINUTES = 5

# Support escalation begins after three unsuccessful rounds.
SUPPORT_ESCALATION_ROUND = 3


def get_search_radius(round_number):
    """
    Calculate the search radius for a matching round.

    Round 1: 10 km
    Round 2: 20 km
    Round 3 onwards: 30 km
    """

    return min(
        round_number * SEARCH_RADIUS_INCREMENT_KM,
        MAX_SEARCH_RADIUS_KM,
    )


@transaction.atomic
def create_matching_offers(booking_id):
    """
    Start the next technician matching round for a booking.

    This function:
    1. Locks the booking against concurrent matching attempts.
    2. Expires overdue technician offers.
    3. Checks whether earlier offers are still pending.
    4. Escalates to support after three unsuccessful rounds.
    5. Finds eligible technicians.
    6. Creates simultaneous offers.
    7. Updates matching information.

    Returns:
        A dictionary describing the matching result.
    """

    now = timezone.now()

    # Lock the booking so two matching processes cannot
    # start a new round simultaneously.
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

    # Only active bookings can enter matching.
    if booking.status not in (
        Booking.Status.PENDING,
        Booking.Status.OFFERING,
    ):
        return {
            "success": False,
            "message": "Booking is not available for matching.",
            "booking_status": booking.status,
        }

    # Expire offers whose response deadlines have passed.
    expired_offers = BookingOffer.objects.filter(
        booking=booking,
        status=BookingOffer.Status.PENDING,
        expires_at__lte=now,
    )

    expired_count = expired_offers.update(
        status=BookingOffer.Status.EXPIRED,
        responded_at=now,
    )

    # Check whether any technician still has an active offer.
    pending_offers_exist = BookingOffer.objects.filter(
        booking=booking,
        status=BookingOffer.Status.PENDING,
        expires_at__gt=now,
    ).exists()

    if pending_offers_exist:
        return {
            "success": True,
            "message": "Waiting for technician responses.",
            "booking_id": booking.id,
            "expired_offers": expired_count,
            "matching_round": booking.matching_round,
        }

    # Previous matching round has finished without acceptance.
    # Escalate once the third round has been exhausted.
    support_escalated = False

    if (
        booking.matching_round >= SUPPORT_ESCALATION_ROUND
        and booking.support_escalated_at is None
    ):
        booking.support_escalated_at = now
        support_escalated = True

    # Calculate the next matching round and search radius.
    next_round = booking.matching_round + 1

    search_radius = get_search_radius(next_round)

    # Temporarily update the booking so the matching engine
    # uses the correct radius.
    booking.search_radius_km = search_radius

    # Find the best eligible technicians.
    eligible_technicians = find_eligible_technicians(
        booking,
        limit=MAX_TECHNICIANS_PER_ROUND,
    )

    # Record the matching attempt.
    booking.matching_round = next_round
    booking.last_matching_at = now
    booking.status = Booking.Status.OFFERING

    booking.save(
        update_fields=[
            "matching_round",
            "search_radius_km",
            "last_matching_at",
            "status",
            "support_escalated_at",
            "updated_at",
        ]
    )

    # Keep the customer-facing repair request status synchronized.
    if booking.repair_request.status != booking.repair_request.Status.OFFERING:
        booking.repair_request.status = (
            booking.repair_request.Status.OFFERING
        )
        booking.repair_request.save(update_fields=["status", "updated_at"])

    # No eligible technicians were found.
    if not eligible_technicians:

        next_retry = now + timedelta(
            minutes=EMPTY_ROUND_RETRY_MINUTES
        )

        booking.next_matching_at = next_retry

        booking.save(
            update_fields=[
                "next_matching_at",
                "updated_at",
            ]
        )

        if support_escalated:
            BookingStatusHistory.objects.create(
                booking=booking,
                old_status=Booking.Status.OFFERING,
                new_status=Booking.Status.OFFERING,
                note=(
                    "Support escalation triggered after three "
                    "unsuccessful matching rounds."
                ),
            )

        return {
            "success": True,
            "message": "No eligible technicians found.",
            "booking_id": booking.id,
            "matching_round": next_round,
            "search_radius_km": search_radius,
            "offers_created": 0,
            "next_matching_at": next_retry,
            "support_escalated": support_escalated,
        }

    # Create all technician offers with the same creation time
    # and individual five-minute expiry timestamps.
    expires_at = now + timedelta(
        minutes=OFFER_RESPONSE_MINUTES
    )

    offers = [
        BookingOffer(
            booking=booking,
            technician=item["technician"],
            round_number=next_round,
            status=BookingOffer.Status.PENDING,
            offered_at=now,
            expires_at=expires_at,
        )
        for item in eligible_technicians
    ]

    # Save all offers in one database operation.
    BookingOffer.objects.bulk_create(offers)

    # The next matching attempt becomes due when these offers expire.
    booking.next_matching_at = expires_at

    booking.save(
        update_fields=[
            "next_matching_at",
            "updated_at",
        ]
    )

    if support_escalated:
        BookingStatusHistory.objects.create(
            booking=booking,
            old_status=Booking.Status.OFFERING,
            new_status=Booking.Status.OFFERING,
            note=(
                "Support escalation triggered after three "
                "unsuccessful matching rounds. Automated matching "
                "will continue."
            ),
        )

    return {
        "success": True,
        "message": "Technician offers created successfully.",
        "booking_id": booking.id,
        "matching_round": next_round,
        "search_radius_km": search_radius,
        "offers_created": len(offers),
        "technician_ids": [
            item["technician"].id
            for item in eligible_technicians
        ],
        "expires_at": expires_at,
        "support_escalated": support_escalated,
    }
