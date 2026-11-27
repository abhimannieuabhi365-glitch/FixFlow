
from datetime import timedelta

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from repairs.models import RepairRequest
from services.models import Service
from technicians.models import TechnicianProfile


def get_offer_expiry():
    """Return an expiry time five minutes from now."""
    return timezone.now() + timedelta(minutes=5)


class Booking(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        OFFERING = "OFFERING", "Offering to Technicians"
        ACCEPTED = "ACCEPTED", "Accepted"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"
        EXPIRED = "EXPIRED", "Expired"

    repair_request = models.OneToOneField(
        RepairRequest,
        on_delete=models.PROTECT,
        related_name="booking",
    )

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="bookings",
    )

    service = models.ForeignKey(
        Service,
        on_delete=models.PROTECT,
        related_name="bookings",
    )

    assigned_technician = models.ForeignKey(
        TechnicianProfile,
        on_delete=models.PROTECT,
        related_name="assigned_bookings",
        null=True,
        blank=True,
    )

    scheduled_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )

    final_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )

    # Automated technician matching

    matching_round = models.PositiveIntegerField(default=0)

    search_radius_km = models.PositiveSmallIntegerField(default=10)

    last_matching_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    next_matching_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
    )

    # Support escalation

    support_escalated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    support_assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="supported_bookings",
        null=True,
        blank=True,
        limit_choices_to={"role": "SUPPORT"},
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Booking #{self.pk} - {self.status}"


class BookingOffer(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACCEPTED = "ACCEPTED", "Accepted"
        REJECTED = "REJECTED", "Rejected"
        EXPIRED = "EXPIRED", "Expired"
        WITHDRAWN = "WITHDRAWN", "Withdrawn"

    booking = models.ForeignKey(
        Booking,
        on_delete=models.CASCADE,
        related_name="offers",
    )

    technician = models.ForeignKey(
        TechnicianProfile,
        on_delete=models.PROTECT,
        related_name="booking_offers",
    )

    round_number = models.PositiveSmallIntegerField(default=1)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )

    offered_at = models.DateTimeField(default=timezone.now)

    expires_at = models.DateTimeField(
        default=get_offer_expiry,
        db_index=True,
    )

    responded_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-offered_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["booking", "technician", "round_number"],
                name="unique_booking_technician_round",
            )
        ]

    def __str__(self):
        return (
            f"Booking #{self.booking_id} - "
            f"{self.technician.user.username} - {self.status}"
        )


class BookingStatusHistory(models.Model):

    booking = models.ForeignKey(
        Booking,
        on_delete=models.CASCADE,
        related_name="status_history",
    )

    old_status = models.CharField(
        max_length=20,
        choices=Booking.Status.choices,
        blank=True,
    )

    new_status = models.CharField(
        max_length=20,
        choices=Booking.Status.choices,
    )

    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="booking_status_changes",
        null=True,
        blank=True,
    )

    note = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        verbose_name_plural = "Booking status histories"

    def __str__(self):
        return (
            f"Booking #{self.booking_id}: "
            f"{self.old_status or 'NEW'} -> {self.new_status}"
        )
