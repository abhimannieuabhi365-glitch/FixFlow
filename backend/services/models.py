
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models


class ServiceCategory(models.Model):

    name = models.CharField(max_length=100, unique=True)

    slug = models.SlugField(max_length=120, unique=True)

    description = models.TextField(blank=True)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "Service Categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Service(models.Model):

    category = models.ForeignKey(
        ServiceCategory,
        on_delete=models.PROTECT,
        related_name="services",
    )

    name = models.CharField(max_length=150)

    slug = models.SlugField(max_length=170, unique=True)

    description = models.TextField(blank=True)

    # Indicative starting price in INR.
    # The final repair price can be decided after inspection.
    base_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )

    estimated_duration_minutes = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["category", "name"],
                name="unique_service_name_per_category",
            )
        ]

    def __str__(self):
        return f"{self.category.name} - {self.name}"


class TechnicianService(models.Model):

    technician = models.ForeignKey(
        "technicians.TechnicianProfile",
        on_delete=models.CASCADE,
        related_name="provided_services",
    )

    service = models.ForeignKey(
        Service,
        on_delete=models.CASCADE,
        related_name="technicians",
    )

    years_of_experience = models.PositiveSmallIntegerField(
        default=0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(60),
        ],
    )

    is_verified = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["service__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["technician", "service"],
                name="unique_technician_service",
            )
        ]

    def __str__(self):
        return (
            f"{self.technician.user.username} - "
            f"{self.service.name}"
        )
