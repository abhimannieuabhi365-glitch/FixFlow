
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from bookings.models import Booking, BookingOffer
from bookings.services.rejection import reject_booking_offer
from repairs.models import RepairRequest
from services.models import (
    Service,
    ServiceCategory,
    TechnicianService,
)
from technicians.models import TechnicianProfile


User = get_user_model()


class BookingOfferRejectionTests(TestCase):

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
            username="reject_customer",
            email="reject_customer@example.com",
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
            "reject_technician_one"
        )

        self.technician_two = self.create_technician(
            "reject_technician_two"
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

    def test_technician_can_reject_own_offer(self):
        result = reject_booking_offer(
            self.offer_one.id,
            self.technician_one.user,
        )

        self.assertTrue(result["success"])

        self.offer_one.refresh_from_db()

        self.assertEqual(
            self.offer_one.status,
            BookingOffer.Status.REJECTED,
        )

        self.assertIsNotNone(self.offer_one.responded_at)

    def test_rejection_does_not_change_booking_assignment(self):
        result = reject_booking_offer(
            self.offer_one.id,
            self.technician_one.user,
        )

        self.assertTrue(result["success"])

        self.booking.refresh_from_db()

        self.assertIsNone(self.booking.assigned_technician)
        self.assertEqual(
            self.booking.status,
            Booking.Status.OFFERING,
        )

    def test_other_technician_cannot_reject_offer(self):
        result = reject_booking_offer(
            self.offer_one.id,
            self.technician_two.user,
        )

        self.assertFalse(result["success"])
        self.assertIn("not authorized", result["message"].lower())

        self.offer_one.refresh_from_db()

        self.assertEqual(
            self.offer_one.status,
            BookingOffer.Status.PENDING,
        )

    def test_expired_offer_cannot_be_rejected(self):
        self.offer_one.expires_at = (
            timezone.now() - timedelta(seconds=1)
        )

        self.offer_one.save(update_fields=["expires_at"])

        result = reject_booking_offer(
            self.offer_one.id,
            self.technician_one.user,
        )

        self.assertFalse(result["success"])

        self.offer_one.refresh_from_db()

        self.assertEqual(
            self.offer_one.status,
            BookingOffer.Status.EXPIRED,
        )

        self.assertIsNotNone(self.offer_one.responded_at)

    def test_accepted_offer_cannot_be_rejected(self):
        self.offer_one.status = BookingOffer.Status.ACCEPTED
        self.offer_one.save(update_fields=["status"])

        self.booking.status = Booking.Status.ACCEPTED
        self.booking.assigned_technician = self.technician_one
        self.booking.save(
            update_fields=["status", "assigned_technician"]
        )

        result = reject_booking_offer(
            self.offer_one.id,
            self.technician_one.user,
        )

        self.assertFalse(result["success"])

        self.offer_one.refresh_from_db()

        self.assertEqual(
            self.offer_one.status,
            BookingOffer.Status.ACCEPTED,
        )

    def test_withdrawn_offer_cannot_be_rejected(self):
        self.offer_one.status = BookingOffer.Status.WITHDRAWN
        self.offer_one.save(update_fields=["status"])

        result = reject_booking_offer(
            self.offer_one.id,
            self.technician_one.user,
        )

        self.assertFalse(result["success"])

        self.offer_one.refresh_from_db()

        self.assertEqual(
            self.offer_one.status,
            BookingOffer.Status.WITHDRAWN,
        )

    def test_next_matching_waits_for_other_pending_offers(self):
        result = reject_booking_offer(
            self.offer_one.id,
            self.technician_one.user,
        )

        self.assertTrue(result["success"])

        self.booking.refresh_from_db()

        self.assertIsNone(self.booking.next_matching_at)

        self.offer_two.refresh_from_db()

        self.assertEqual(
            self.offer_two.status,
            BookingOffer.Status.PENDING,
        )

    def test_next_matching_becomes_due_after_all_offers_are_answered(self):
        first_result = reject_booking_offer(
            self.offer_one.id,
            self.technician_one.user,
        )

        self.assertTrue(first_result["success"])

        second_result = reject_booking_offer(
            self.offer_two.id,
            self.technician_two.user,
        )

        self.assertTrue(second_result["success"])

        self.booking.refresh_from_db()

        self.assertIsNotNone(self.booking.next_matching_at)
        self.assertLessEqual(
            self.booking.next_matching_at,
            timezone.now(),
        )

    def test_nonexistent_offer_returns_failure(self):
        result = reject_booking_offer(
            999999,
            self.technician_one.user,
        )

        self.assertFalse(result["success"])
        self.assertIn("does not exist", result["message"].lower())
