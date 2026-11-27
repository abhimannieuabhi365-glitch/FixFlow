
from django.conf import settings
from django.core.validators import (
    MaxValueValidator,
    MinValueValidator,
)
from django.db import models


class TechnicianProfile(models.Model):

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="technician_profile",
    )

    profile_picture = models.ImageField(
        upload_to="technicians/profile_pictures/",
        blank=True,
        null=True,
    )

    bio = models.TextField(blank=True)

    years_of_experience = models.PositiveSmallIntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(60)],
    )

    business_name = models.CharField(
        max_length=150,
        blank=True,
    )

    service_radius_km = models.PositiveSmallIntegerField(
        default=10,
    )

    # Technician location

    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(-90),
            MaxValueValidator(90),
        ],
    )

    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(-180),
            MaxValueValidator(180),
        ],
    )

    is_available = models.BooleanField(default=True)

    is_verified = models.BooleanField(default=False)

    average_rating = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=0.00,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(5),
        ],
    )

    total_reviews = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Technician - {self.user.username}"


class TechnicianSkill(models.Model):

    technician = models.ForeignKey(
        TechnicianProfile,
        on_delete=models.CASCADE,
        related_name="skills",
    )

    skill_name = models.CharField(max_length=100)

    description = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["technician", "skill_name"],
                name="unique_technician_skill",
            )
        ]

    def __str__(self):
        return f"{self.technician.user.username} - {self.skill_name}"
