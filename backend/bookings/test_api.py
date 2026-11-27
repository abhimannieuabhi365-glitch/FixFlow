
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from rest_framework.test import APIClient

from bookings.models import Booking, BookingOffer
from repairs.models import RepairRequest
from services.models import (
    Service,
    ServiceCategory,
    TechnicianService,
)
from technicians.models import TechnicianProfile


User = get_user_model()


class BookingAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()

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
            username="api_customer",
            email="api_customer@example.com",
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
            "api_technician_one"
        )

        self.technician_two = self.create_technician(
            "api_technician_two"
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

    def test_technician_can_view_own_offers(self):
        self.client.force_authenticate(
            user=self.technician_one.user
        )

        response = self.client.get(
            "/api/v1/bookings/offers/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)

        self.assertEqual(
            response.data[0]["id"],
            self.offer_one.id,
        )

    def test_technician_cannot_view_another_technicians_offers(self):
        self.client.force_authenticate(
            user=self.technician_one.user
        )

        response = self.client.get(
            "/api/v1/bookings/offers/"
        )

        returned_offer_ids = {
            offer["id"] for offer in response.data
        }

        self.assertIn(self.offer_one.id, returned_offer_ids)
        self.assertNotIn(self.offer_two.id, returned_offer_ids)

    def test_customer_cannot_view_technician_offers(self):
        self.client.force_authenticate(
            user=self.customer
        )

        response = self.client.get(
            "/api/v1/bookings/offers/"
        )

        self.assertEqual(response.status_code, 403)

    def test_technician_can_accept_own_offer_through_api(self):
        self.client.force_authenticate(
            user=self.technician_one.user
        )

        response = self.client.post(
            f"/api/v1/bookings/offers/{self.offer_one.id}/accept/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["success"])

        self.booking.refresh_from_db()

        self.assertEqual(
            self.booking.status,
            Booking.Status.ACCEPTED,
        )

        self.assertEqual(
            self.booking.assigned_technician,
            self.technician_one,
        )

    def test_technician_cannot_accept_another_technicians_offer(self):
        self.client.force_authenticate(
            user=self.technician_two.user
        )

        response = self.client.post(
            f"/api/v1/bookings/offers/{self.offer_one.id}/accept/"
        )

        self.assertEqual(response.status_code, 403)

        self.booking.refresh_from_db()

        self.assertIsNone(
            self.booking.assigned_technician
        )

    def test_customer_cannot_accept_technician_offer(self):
        self.client.force_authenticate(
            user=self.customer
        )

        response = self.client.post(
            f"/api/v1/bookings/offers/{self.offer_one.id}/accept/"
        )

        self.assertEqual(response.status_code, 403)

    def test_unauthenticated_user_cannot_view_offers(self):
        response = self.client.get(
            "/api/v1/bookings/offers/"
        )

        self.assertEqual(response.status_code, 401)

    # Rejection API tests

    def test_technician_can_reject_own_offer_through_api(self):
        self.client.force_authenticate(
            user=self.technician_one.user
        )

        response = self.client.post(
            f"/api/v1/bookings/offers/{self.offer_one.id}/reject/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["success"])

        self.offer_one.refresh_from_db()

        self.assertEqual(
            self.offer_one.status,
            BookingOffer.Status.REJECTED,
        )

        self.assertIsNotNone(self.offer_one.responded_at)

    def test_technician_cannot_reject_another_technicians_offer(self):
        self.client.force_authenticate(
            user=self.technician_two.user
        )

        response = self.client.post(
            f"/api/v1/bookings/offers/{self.offer_one.id}/reject/"
        )

        self.assertEqual(response.status_code, 403)

        self.offer_one.refresh_from_db()

        self.assertEqual(
            self.offer_one.status,
            BookingOffer.Status.PENDING,
        )

    def test_customer_cannot_reject_technician_offer(self):
        self.client.force_authenticate(
            user=self.customer
        )

        response = self.client.post(
            f"/api/v1/bookings/offers/{self.offer_one.id}/reject/"
        )

        self.assertEqual(response.status_code, 403)

    def test_expired_offer_cannot_be_rejected_through_api(self):
        self.offer_one.expires_at = (
            timezone.now() - timedelta(seconds=1)
        )

        self.offer_one.save(update_fields=["expires_at"])

        self.client.force_authenticate(
            user=self.technician_one.user
        )

        response = self.client.post(
            f"/api/v1/bookings/offers/{self.offer_one.id}/reject/"
        )

        self.assertEqual(response.status_code, 409)

        self.offer_one.refresh_from_db()

        self.assertEqual(
            self.offer_one.status,
            BookingOffer.Status.EXPIRED,
        )
