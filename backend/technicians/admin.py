
from django.contrib import admin

from .models import TechnicianProfile, TechnicianSkill


class TechnicianSkillInline(admin.TabularInline):
    model = TechnicianSkill
    extra = 1


@admin.register(TechnicianProfile)
class TechnicianProfileAdmin(admin.ModelAdmin):

    list_display = (
        "user",
        "business_name",
        "years_of_experience",
        "is_available",
        "is_verified",
        "average_rating",
    )

    list_filter = (
        "is_available",
        "is_verified",
    )

    search_fields = (
        "user__username",
        "user__email",
        "business_name",
    )

    inlines = [TechnicianSkillInline]


@admin.register(TechnicianSkill)
class TechnicianSkillAdmin(admin.ModelAdmin):

    list_display = (
        "technician",
        "skill_name",
        "created_at",
    )

    search_fields = (
        "skill_name",
        "technician__user__username",
    )
