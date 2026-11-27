
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase

from bookings.models import Booking
from bookings.services.creation import create_customer_booking
from repairs.models import RepairRequest
from services.models import Service, ServiceCategory


User = get_user_model()


class CustomerBookingCreationTests(TestCase):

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
            username="creation_customer",
            email="creation_customer@example.com",
            password="test-password-123",
            role="CUSTOMER",
        )

        self.repair_request_data = {
            "service": self.service,
            "title": "Fan not working",
            "description": "The ceiling fan is not working properly.",
            "address": "Test Address",
            "city": "Kannur",
            "postal_code": "670001",
            "latitude": "11.874500",
            "longitude": "75.370400",
        }

    @patch("bookings.services.creation.create_matching_offers")
    def test_customer_can_create_booking(self, mock_matching):
        mock_matching.return_value = {
            "success": True,
            "message": "Matching started successfully.",
            "offers_created": 2,
        }

        result = create_customer_booking(
            customer=self.customer,
            repair_request_data=self.repair_request_data,
        )

        self.assertTrue(result["success"])

        repair_request = result["repair_request"]
        booking = result["booking"]

        self.assertTrue(
            RepairRequest.objects.filter(id=repair_request.id).exists()
        )

        self.assertTrue(
            Booking.objects.filter(id=booking.id).exists()
        )

        self.assertEqual(repair_request.customer, self.customer)
        self.assertEqual(repair_request.service, self.service)

        self.assertEqual(booking.customer, self.customer)
        self.assertEqual(booking.service, self.service)
        self.assertEqual(booking.repair_request, repair_request)

        self.assertEqual(booking.status, Booking.Status.PENDING)

        mock_matching.assert_called_once_with(booking.id)

        self.assertEqual(
            result["matching"]["offers_created"],
            2,
        )

    def test_non_customer_cannot_create_booking(self):
        technician = User.objects.create_user(
            username="creation_technician",
            email="creation_technician@example.com",
            password="test-password-123",
            role="TECHNICIAN",
        )

        result = create_customer_booking(
            customer=technician,
            repair_request_data=self.repair_request_data,
        )

        self.assertFalse(result["success"])
        self.assertIn("Only customers", result["message"])

        self.assertEqual(RepairRequest.objects.count(), 0)
        self.assertEqual(Booking.objects.count(), 0)

    @patch("bookings.services.creation.create_matching_offers")
    def test_matching_failure_rolls_back_booking_and_repair_request(
        self,
        mock_matching,
    ):
        mock_matching.return_value = {
            "success": False,
            "message": "Matching service failed.",
        }

        with self.assertRaises(RuntimeError):
            create_customer_booking(
                customer=self.customer,
                repair_request_data=self.repair_request_data,
            )

        self.assertEqual(RepairRequest.objects.count(), 0)
        self.assertEqual(Booking.objects.count(), 0)

        mock_matching.assert_called_once()
