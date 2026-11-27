
from django.contrib import admin
from .models import ServiceCategory, Service, TechnicianService


class ServiceInline(admin.TabularInline):
    model = Service
    extra = 1
    fields = ("name", "slug", "base_price", "is_active")
    show_change_link = True


@admin.register(ServiceCategory)
class ServiceCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}
    inlines = [ServiceInline]


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "category",
        "base_price",
        "estimated_duration_minutes",
        "is_active",
    )
    list_filter = ("category", "is_active")
    search_fields = ("name", "description", "category__name")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(TechnicianService)
class TechnicianServiceAdmin(admin.ModelAdmin):
    list_display = (
        "technician",
        "service",
        "years_of_experience",
        "is_verified",
        "created_at",
    )
    list_filter = ("is_verified", "service__category")
    search_fields = (
        "technician__user__username",
        "service__name",
    )
