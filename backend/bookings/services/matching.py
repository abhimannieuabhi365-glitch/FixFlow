
import math

from bookings.models import BookingOffer
from services.models import TechnicianService


# Maximum number of technicians to receive offers in one round.
MAX_TECHNICIANS_PER_ROUND = 10


def calculate_distance_km(lat1, lon1, lat2, lon2):
    """
    Calculate the geographical distance between two coordinates
    using the Haversine formula.

    Returns:
        Distance in kilometres.
    """

    lat1 = float(lat1)
    lon1 = float(lon1)
    lat2 = float(lat2)
    lon2 = float(lon2)

    # Convert degrees into radians.
    lat1 = math.radians(lat1)
    lon1 = math.radians(lon1)
    lat2 = math.radians(lat2)
    lon2 = math.radians(lon2)

    # Differences between coordinates.
    delta_lat = lat2 - lat1
    delta_lon = lon2 - lon1

    # Haversine formula.
    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(delta_lon / 2) ** 2
    )

    # Prevent floating-point rounding errors.
    a = min(1.0, max(0.0, a))

    central_angle = 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a),
    )

    # Mean radius of Earth in kilometres.
    earth_radius_km = 6371.0

    return earth_radius_km * central_angle


def find_eligible_technicians(
    booking,
    limit=MAX_TECHNICIANS_PER_ROUND,
):
    """
    Find and rank eligible technicians for a booking.

    Eligibility requirements:
    - Customer location must be available.
    - Requested service must be active.
    - Technician must provide the requested service.
    - Technician profile must be verified.
    - Technician service association must be verified.
    - Technician must be available.
    - Technician must have location coordinates.
    - Distance must be within both applicable service radii.
    - Technician must not have received an earlier offer
      for this booking.

    Ranking priority:
    1. Shorter geographical distance.
    2. Higher average rating.
    3. Greater service-specific experience.

    Returns:
        A list of dictionaries containing technician details
        and calculated distance.
    """

    if limit <= 0:
        raise ValueError("The technician limit must be positive.")

    repair_request = booking.repair_request

    customer_latitude = repair_request.latitude
    customer_longitude = repair_request.longitude

    if customer_latitude is None or customer_longitude is None:
        raise ValueError(
            "Customer location is required for technician matching."
        )

    if not booking.service.is_active:
        return []

    # Find technicians who have already received an offer
    # for this booking, regardless of the offer's status.
    previously_contacted_ids = (
        BookingOffer.objects
        .filter(booking=booking)
        .values_list("technician_id", flat=True)
    )

    # Retrieve technicians registered for the requested service.
    technician_services = (
        TechnicianService.objects
        .filter(
            service=booking.service,
            service__is_active=True,
            is_verified=True,
            technician__is_verified=True,
            technician__is_available=True,
            technician__user__is_active=True,
            technician__latitude__isnull=False,
            technician__longitude__isnull=False,
        )
        .exclude(
            technician_id__in=previously_contacted_ids
        )
        .select_related(
            "technician",
            "technician__user",
            "service",
        )
        .distinct()
    )

    eligible_technicians = []

    for technician_service in technician_services:

        technician = technician_service.technician

        distance = calculate_distance_km(
            customer_latitude,
            customer_longitude,
            technician.latitude,
            technician.longitude,
        )

        # Both the booking radius and the technician's own
        # service radius must be respected.
        allowed_radius = min(
            booking.search_radius_km,
            technician.service_radius_km,
        )

        if distance > allowed_radius:
            continue

        eligible_technicians.append({
            "technician": technician,
            "technician_service": technician_service,
            "distance_km": round(distance, 2),
            "average_rating": float(technician.average_rating),
            "years_of_experience": (
                technician_service.years_of_experience
            ),
        })

    # Rank technicians:
    # 1. Closest first.
    # 2. Highest average rating.
    # 3. Most experience in the requested service.
    eligible_technicians.sort(
        key=lambda item: (
            item["distance_km"],
            -item["average_rating"],
            -item["years_of_experience"],
        )
    )

    return eligible_technicians[:limit]
