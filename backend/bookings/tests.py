
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from bookings.models import Booking, BookingOffer
from bookings.services.matching import (
    calculate_distance_km,
    find_eligible_technicians,
)
from repairs.models import RepairRequest
from services.models import (
    Service,
    ServiceCategory,
    TechnicianService,
)
from technicians.models import TechnicianProfile


User = get_user_model()


class HaversineDistanceTests(TestCase):

    def test_same_coordinates_return_zero(self):
        distance = calculate_distance_km(
            11.8745, 75.3704,
            11.8745, 75.3704,
        )

        self.assertEqual(distance, 0)

    def test_distance_between_known_coordinates(self):
        # Approximately 111.2 km along the equator.
        distance = calculate_distance_km(
            0, 0,
            0, 1,
        )

        self.assertAlmostEqual(distance, 111.19, delta=0.2)

    def test_distance_is_symmetric(self):
        distance_one = calculate_distance_km(
            11.8745, 75.3704,
            11.9000, 75.4000,
        )

        distance_two = calculate_distance_km(
            11.9000, 75.4000,
            11.8745, 75.3704,
        )

        self.assertAlmostEqual(distance_one, distance_two, places=6)


class TechnicianMatchingTests(TestCase):

    def setUp(self):

        # Create a service category and service.
        self.category = ServiceCategory.objects.create(
            name="Electrical Services",
            slug="electrical-services",
        )

        self.service = Service.objects.create(
            category=self.category,
            name="Fan Installation and Repair",
            slug="fan-installation-and-repair",
        )

        # Customer account.
        self.customer = User.objects.create_user(
            username="test_customer",
            email="customer@example.com",
            password="test-password-123",
            role="CUSTOMER",
        )

        # Customer repair request at a fixed location.
        self.repair_request = RepairRequest.objects.create(
            customer=self.customer,
            service=self.service,
            title="Ceiling fan not working",
            description="The ceiling fan is not rotating properly.",
            address="Test Address",
            city="Kannur",
            postal_code="670001",
            latitude=Decimal("11.874500"),
            longitude=Decimal("75.370400"),
        )

        # Create booking.
        self.booking = Booking.objects.create(
            repair_request=self.repair_request,
            customer=self.customer,
            service=self.service,
            search_radius_km=10,
        )

    def create_technician(
        self,
        username,
        latitude,
        longitude,
        rating="4.50",
        experience=3,
        verified=True,
        service_verified=True,
        available=True,
        service_radius=10,
    ):

        user = User.objects.create_user(
            username=username,
            email=f"{username}@example.com",
            password="test-password-123",
            role="TECHNICIAN",
        )

        technician = TechnicianProfile.objects.create(
            user=user,
            latitude=Decimal(str(latitude)),
            longitude=Decimal(str(longitude)),
            average_rating=Decimal(rating),
            is_verified=verified,
            is_available=available,
            service_radius_km=service_radius,
        )

        TechnicianService.objects.create(
            technician=technician,
            service=self.service,
            years_of_experience=experience,
            is_verified=service_verified,
        )

        return technician

    def test_finds_eligible_technician(self):

        technician = self.create_technician(
            username="eligible_technician",
            latitude="11.880000",
            longitude="75.370400",
        )

        results = find_eligible_technicians(self.booking)

        self.assertEqual(len(results), 1)
        self.assertEqual(
            results[0]["technician"],
            technician,
        )

    def test_excludes_unverified_technician(self):

        self.create_technician(
            username="unverified_technician",
            latitude="11.880000",
            longitude="75.370400",
            verified=False,
        )

        results = find_eligible_technicians(self.booking)

        self.assertEqual(len(results), 0)

    def test_excludes_unavailable_technician(self):

        self.create_technician(
            username="unavailable_technician",
            latitude="11.880000",
            longitude="75.370400",
            available=False,
        )

        results = find_eligible_technicians(self.booking)

        self.assertEqual(len(results), 0)

    def test_excludes_unverified_service_association(self):

        self.create_technician(
            username="unverified_service_technician",
            latitude="11.880000",
            longitude="75.370400",
            service_verified=False,
        )

        results = find_eligible_technicians(self.booking)

        self.assertEqual(len(results), 0)

    def test_excludes_technician_outside_search_radius(self):

        self.create_technician(
            username="far_technician",
            latitude="12.050000",
            longitude="75.370400",
        )

        results = find_eligible_technicians(self.booking)

        self.assertEqual(len(results), 0)

    def test_respects_technician_service_radius(self):

        self.create_technician(
            username="limited_radius_technician",
            latitude="11.920000",
            longitude="75.370400",
            service_radius=2,
        )

        results = find_eligible_technicians(self.booking)

        self.assertEqual(len(results), 0)

    def test_excludes_previously_contacted_technician(self):

        technician = self.create_technician(
            username="previously_contacted",
            latitude="11.880000",
            longitude="75.370400",
        )

        BookingOffer.objects.create(
            booking=self.booking,
            technician=technician,
            round_number=1,
        )

        self.booking.matching_round = 2
        self.booking.save(update_fields=["matching_round"])

        results = find_eligible_technicians(self.booking)

        self.assertEqual(len(results), 0)

    def test_ranks_nearest_technician_first(self):

        farther = self.create_technician(
            username="farther_technician",
            latitude="11.900000",
            longitude="75.370400",
            rating="5.00",
        )

        nearer = self.create_technician(
            username="nearer_technician",
            latitude="11.880000",
            longitude="75.370400",
            rating="4.00",
        )

        results = find_eligible_technicians(self.booking)

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["technician"], nearer)
        self.assertEqual(results[1]["technician"], farther)

    def test_respects_technician_limit(self):

        for index in range(12):
            self.create_technician(
                username=f"limit_technician_{index}",
                latitude="11.880000",
                longitude="75.370400",
            )

        results = find_eligible_technicians(
            self.booking,
            limit=5,
        )

        self.assertEqual(len(results), 5)

    def test_requires_customer_coordinates(self):

        self.repair_request.latitude = None
        self.repair_request.save(update_fields=["latitude"])

        with self.assertRaisesMessage(
            ValueError,
            "Customer location is required",
        ):
            find_eligible_technicians(self.booking)

    def test_rejects_non_positive_limit(self):

        with self.assertRaisesMessage(
            ValueError,
            "The technician limit must be positive.",
        ):
            find_eligible_technicians(self.booking, limit=0)
