
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from bookings.models import (
    Booking,
    BookingOffer,
    BookingStatusHistory,
)
from bookings.services.acceptance import accept_booking_offer
from repairs.models import RepairRequest
from services.models import (
    Service,
    ServiceCategory,
    TechnicianService,
)
from technicians.models import TechnicianProfile


User = get_user_model()


class BookingOfferAcceptanceTests(TestCase):

    def setUp(self):
        self.category = ServiceCategory.objects.create(
            name="Electrical Services",
            slug="electrical-services",
        )

        self.service = Service.objects.create(
            category=self.category,
            name="Fan Repair",
            slug="fan-repair",
            is_active=True,
        )

        self.customer = User.objects.create_user(
            username="accept_customer",
            email="accept_customer@example.com",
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
            status=Booking.Status.OFFERING,
            matching_round=1,
        )

        self.technician_one = self.create_technician(
            "accept_technician_one"
        )

        self.technician_two = self.create_technician(
            "accept_technician_two"
        )

        self.offer_one = self.create_offer(
            self.technician_one
        )

        self.offer_two = self.create_offer(
            self.technician_two
        )

    def create_technician(self, username):
        user = User.objects.create_user(
            username=username,
            email=f"{username}@example.com",
            password="test-password-123",
            role="TECHNICIAN",
        )

        technician = TechnicianProfile.objects.create(
            user=user,
            latitude=Decimal("11.894500"),
            longitude=Decimal("75.370400"),
            is_verified=True,
            is_available=True,
            service_radius_km=30,
        )

        TechnicianService.objects.create(
            technician=technician,
            service=self.service,
            years_of_experience=3,
            is_verified=True,
        )

        return technician

    def create_offer(self, technician):
        now = timezone.now()

        return BookingOffer.objects.create(
            booking=self.booking,
            technician=technician,
            round_number=1,
            status=BookingOffer.Status.PENDING,
            offered_at=now,
            expires_at=now + timedelta(minutes=5),
        )

    def test_valid_offer_is_accepted(self):
        result = accept_booking_offer(
            self.offer_one.id,
            self.technician_one.user,
        )

        self.assertTrue(result["success"])

        self.booking.refresh_from_db()
        self.offer_one.refresh_from_db()
        self.repair_request.refresh_from_db()

        self.assertEqual(
            self.booking.status,
            Booking.Status.ACCEPTED,
        )

        self.assertEqual(
            self.booking.assigned_technician,
            self.technician_one,
        )

        self.assertEqual(
            self.offer_one.status,
            BookingOffer.Status.ACCEPTED,
        )

        self.assertEqual(
            self.repair_request.status,
            RepairRequest.Status.ACCEPTED,
        )

        self.assertIsNone(self.booking.next_matching_at)

    def test_other_pending_offers_are_withdrawn(self):
        result = accept_booking_offer(
            self.offer_one.id,
            self.technician_one.user,
        )

        self.assertTrue(result["success"])

        self.offer_two.refresh_from_db()

        self.assertEqual(
            self.offer_two.status,
            BookingOffer.Status.WITHDRAWN,
        )

        self.assertIsNotNone(self.offer_two.responded_at)
        self.assertEqual(result["withdrawn_offers"], 1)

    def test_expired_offer_cannot_be_accepted(self):
        self.offer_one.expires_at = (
            timezone.now() - timedelta(seconds=1)
        )

        self.offer_one.save(update_fields=["expires_at"])

        result = accept_booking_offer(
            self.offer_one.id,
            self.technician_one.user,
        )

        self.assertFalse(result["success"])

        self.offer_one.refresh_from_db()
        self.booking.refresh_from_db()

        self.assertEqual(
            self.offer_one.status,
            BookingOffer.Status.EXPIRED,
        )

        self.assertIsNone(self.booking.assigned_technician)

    def test_another_technician_cannot_accept_offer(self):
        result = accept_booking_offer(
            self.offer_one.id,
            self.technician_two.user,
        )

        self.assertFalse(result["success"])

        self.assertIn(
            "not authorized",
            result["message"].lower(),
        )

        self.offer_one.refresh_from_db()

        self.assertEqual(
            self.offer_one.status,
            BookingOffer.Status.PENDING,
        )

    def test_unverified_technician_cannot_accept(self):
        self.technician_one.is_verified = False

        self.technician_one.save(
            update_fields=["is_verified"]
        )

        result = accept_booking_offer(
            self.offer_one.id,
            self.technician_one.user,
        )

        self.assertFalse(result["success"])

        self.booking.refresh_from_db()

        self.assertIsNone(self.booking.assigned_technician)

    def test_unavailable_technician_cannot_accept(self):
        self.technician_one.is_available = False

        self.technician_one.save(
            update_fields=["is_available"]
        )

        result = accept_booking_offer(
            self.offer_one.id,
            self.technician_one.user,
        )

        self.assertFalse(result["success"])

        self.booking.refresh_from_db()

        self.assertIsNone(self.booking.assigned_technician)

    def test_second_technician_cannot_accept_after_winner(self):
        first_result = accept_booking_offer(
            self.offer_one.id,
            self.technician_one.user,
        )

        second_result = accept_booking_offer(
            self.offer_two.id,
            self.technician_two.user,
        )

        self.assertTrue(first_result["success"])
        self.assertFalse(second_result["success"])

        self.booking.refresh_from_db()
        self.offer_two.refresh_from_db()

        self.assertEqual(
            self.booking.assigned_technician,
            self.technician_one,
        )

        self.assertEqual(
            self.offer_two.status,
            BookingOffer.Status.WITHDRAWN,
        )

    def test_acceptance_creates_status_history(self):
        result = accept_booking_offer(
            self.offer_one.id,
            self.technician_one.user,
        )

        self.assertTrue(result["success"])

        history = BookingStatusHistory.objects.get(
            booking=self.booking,
            new_status=Booking.Status.ACCEPTED,
        )

        self.assertEqual(
            history.old_status,
            Booking.Status.OFFERING,
        )

        self.assertEqual(
            history.changed_by,
            self.technician_one.user,
        )

        self.assertIn(
            self.technician_one.user.username,
            history.note,
        )

    def test_nonexistent_offer_returns_failure(self):
        result = accept_booking_offer(
            999999,
            self.technician_one.user,
        )

        self.assertFalse(result["success"])

    def test_already_withdrawn_offer_cannot_be_accepted(self):
        self.offer_one.status = BookingOffer.Status.WITHDRAWN

        self.offer_one.save(update_fields=["status"])

        result = accept_booking_offer(
            self.offer_one.id,
            self.technician_one.user,
        )

        self.assertFalse(result["success"])

        self.booking.refresh_from_db()

        self.assertIsNone(self.booking.assigned_technician)

