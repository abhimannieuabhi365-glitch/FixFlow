
from django.db import transaction

from bookings.models import Booking
from bookings.services.offers import create_matching_offers
from repairs.models import RepairRequest


@transaction.atomic
def create_customer_booking(customer, repair_request_data):
    """
    Create a repair request and its associated booking.

    Both records are created in one database transaction.
    If either creation fails, the transaction rolls back.

    Args:
        customer: Authenticated customer user.
        repair_request_data: Validated repair request data.

    Returns:
        A dictionary containing the booking, repair request,
        and initial matching result.
    """

    if customer.role != "CUSTOMER":
        return {
            "success": False,
            "message": "Only customers can create repair bookings.",
        }

    # Create the customer's repair request.
    repair_request = RepairRequest.objects.create(
        customer=customer,
        **repair_request_data,
    )

    # Create the associated booking.
    booking = Booking.objects.create(
        repair_request=repair_request,
        customer=customer,
        service=repair_request.service,
        status=Booking.Status.PENDING,
    )

    # Start the first technician matching round.
    matching_result = create_matching_offers(booking.id)

    if not matching_result["success"]:
        raise RuntimeError(
            matching_result["message"]
        )

    # Refresh objects because the matching service
    # may have updated their database status.
    booking.refresh_from_db()
    repair_request.refresh_from_db()

    return {
        "success": True,
        "message": "Repair booking created successfully.",
        "booking": booking,
        "repair_request": repair_request,
        "matching": matching_result,
    }
