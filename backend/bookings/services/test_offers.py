
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from bookings.models import Booking, BookingOffer, BookingStatusHistory
from bookings.services.offers import (
    create_matching_offers,
    get_search_radius,
)
from repairs.models import RepairRequest
from services.models import Service, ServiceCategory, TechnicianService
from technicians.models import TechnicianProfile


User = get_user_model()


class OfferCreationTests(TestCase):

    def setUp(self):
        self.category = ServiceCategory.objects.create(
            name="Electrical Services",
            slug="electrical-services",
        )

        self.service = Service.objects.create(
            category=self.category,
            name="Fan Repair",
            slug="fan-repair",
        )

        self.customer = User.objects.create_user(
            username="offer_customer",
            email="offer_customer@example.com",
            password="test-password-123",
            role="CUSTOMER",
        )

        self.repair_request = RepairRequest.objects.create(
            customer=self.customer,
            service=self.service,
            title="Fan not working",
            description="The ceiling fan is not working properly.",
            address="Test Address",
            city="Kannur",
            postal_code="670001",
            latitude=Decimal("11.874500"),
            longitude=Decimal("75.370400"),
        )

        self.booking = Booking.objects.create(
            repair_request=self.repair_request,
            customer=self.customer,
            service=self.service,
            search_radius_km=10,
        )

    def create_technician(self, username, latitude_offset):
        user = User.objects.create_user(
            username=username,
            email=f"{username}@example.com",
            password="test-password-123",
            role="TECHNICIAN",
        )

        technician = TechnicianProfile.objects.create(
            user=user,
            latitude=Decimal(str(11.874500 + latitude_offset)),
            longitude=Decimal("75.370400"),
            is_verified=True,
            is_available=True,
            service_radius_km=30,
            average_rating=Decimal("4.50"),
        )

        TechnicianService.objects.create(
            technician=technician,
            service=self.service,
            years_of_experience=3,
            is_verified=True,
        )

        return technician

    def expire_pending_offers(self):
        BookingOffer.objects.filter(
            booking=self.booking,
            status=BookingOffer.Status.PENDING,
        ).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

    def test_creates_simultaneous_offers(self):
        technician_one = self.create_technician(
            "offer_technician_one",
            0.02,
        )

        technician_two = self.create_technician(
            "offer_technician_two",
            0.03,
        )

        result = create_matching_offers(self.booking.id)

        self.assertTrue(result["success"])
        self.assertEqual(result["offers_created"], 2)

        offers = BookingOffer.objects.filter(
            booking=self.booking,
        )

        self.assertEqual(offers.count(), 2)

        # Both technicians receive offers in the same round.
        self.assertEqual(
            offers.values_list("round_number", flat=True).distinct().count(),
            1,
        )

        # Both offers have the same response deadline.
        self.assertEqual(
            offers.values_list("expires_at", flat=True).distinct().count(),
            1,
        )

        self.assertEqual(
            set(offers.values_list("technician_id", flat=True)),
            {technician_one.id, technician_two.id},
        )

        self.booking.refresh_from_db()

        self.assertEqual(self.booking.matching_round, 1)
        self.assertEqual(self.booking.search_radius_km, 10)
        self.assertEqual(self.booking.status, Booking.Status.OFFERING)

    def test_does_not_create_new_round_while_offers_are_pending(self):
        self.create_technician(
            "pending_technician",
            0.02,
        )

        first_result = create_matching_offers(self.booking.id)

        second_result = create_matching_offers(self.booking.id)

        self.assertEqual(first_result["offers_created"], 1)
        self.assertIn("Waiting", second_result["message"])

        self.assertEqual(
            BookingOffer.objects.filter(booking=self.booking).count(),
            1,
        )

        self.booking.refresh_from_db()
        self.assertEqual(self.booking.matching_round, 1)

    def test_search_radius_progression(self):
        self.assertEqual(get_search_radius(1), 10)
        self.assertEqual(get_search_radius(2), 20)
        self.assertEqual(get_search_radius(3), 30)
        self.assertEqual(get_search_radius(4), 30)
        self.assertEqual(get_search_radius(5), 30)

    def test_matching_rounds_expand_search_radius(self):
        # Approximately 3 km, 15 km and 25 km from the customer.
        technician_one = self.create_technician(
            "round_one_technician",
            0.027,
        )

        technician_two = self.create_technician(
            "round_two_technician",
            0.135,
        )

        technician_three = self.create_technician(
            "round_three_technician",
            0.225,
        )

        # Round 1: 10 km.
        first_result = create_matching_offers(self.booking.id)

        self.assertEqual(first_result["matching_round"], 1)
        self.assertEqual(first_result["search_radius_km"], 10)
        self.assertEqual(first_result["technician_ids"], [technician_one.id])

        # Simulate no response from the first technician.
        self.expire_pending_offers()

        # Round 2: 20 km.
        second_result = create_matching_offers(self.booking.id)

        self.assertEqual(second_result["matching_round"], 2)
        self.assertEqual(second_result["search_radius_km"], 20)
        self.assertEqual(second_result["technician_ids"], [technician_two.id])

        self.expire_pending_offers()

        # Round 3: 30 km.
        third_result = create_matching_offers(self.booking.id)

        self.assertEqual(third_result["matching_round"], 3)
        self.assertEqual(third_result["search_radius_km"], 30)
        self.assertEqual(third_result["technician_ids"], [technician_three.id])

        self.expire_pending_offers()

        # Next attempt triggers support escalation.
        fourth_result = create_matching_offers(self.booking.id)

        self.booking.refresh_from_db()

        self.assertEqual(fourth_result["matching_round"], 4)
        self.assertTrue(fourth_result["support_escalated"])
        self.assertIsNotNone(self.booking.support_escalated_at)

        # Matching continues even after escalation.
        self.assertEqual(self.booking.status, Booking.Status.OFFERING)
        self.assertIsNotNone(self.booking.next_matching_at)

        self.assertTrue(
            BookingStatusHistory.objects.filter(
                booking=self.booking,
                note__icontains="Support escalation",
            ).exists()
        )

    def test_no_eligible_technicians_schedules_retry(self):
        result = create_matching_offers(self.booking.id)

        self.booking.refresh_from_db()

        self.assertEqual(result["offers_created"], 0)
        self.assertIsNotNone(self.booking.next_matching_at)
        self.assertEqual(self.booking.status, Booking.Status.OFFERING)

    def test_does_not_match_cancelled_booking(self):
        self.booking.status = Booking.Status.CANCELLED
        self.booking.save(update_fields=["status"])

        result = create_matching_offers(self.booking.id)

        self.assertFalse(result["success"])
        self.assertEqual(
            result["booking_status"],
            Booking.Status.CANCELLED,
        )

        self.assertEqual(
            BookingOffer.objects.filter(booking=self.booking).count(),
            0,
        )
