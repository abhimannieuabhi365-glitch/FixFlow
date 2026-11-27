
from django.urls import path

from bookings.views import (
    CustomerBookingCreateView,
    TechnicianOfferListView,
    AcceptBookingOfferView,
    RejectBookingOfferView,
)


urlpatterns = [
    # Customer creates a repair booking.
    path(
        "",
        CustomerBookingCreateView.as_view(),
        name="customer-booking-create",
    ),

    # Technician booking offers.
    path(
        "offers/",
        TechnicianOfferListView.as_view(),
        name="technician-offer-list",
    ),

    # Accept a technician offer.
    path(
        "offers/<int:pk>/accept/",
        AcceptBookingOfferView.as_view(),
        name="accept-booking-offer",
    ),

    # Reject a technician offer.
    path(
        "offers/<int:pk>/reject/",
        RejectBookingOfferView.as_view(),
        name="reject-booking-offer",
    ),
]
