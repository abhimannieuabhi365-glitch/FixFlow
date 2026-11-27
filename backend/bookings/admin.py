
from django.contrib import admin

from .models import Booking, BookingOffer, BookingStatusHistory


class BookingOfferInline(admin.TabularInline):
    model = BookingOffer
    extra = 0
    fields = (
        "technician",
        "round_number",
        "status",
        "offered_at",
        "expires_at",
        "responded_at",
    )
    readonly_fields = (
        "offered_at",
        "responded_at",
    )


class BookingStatusHistoryInline(admin.TabularInline):
    model = BookingStatusHistory
    extra = 0
    fields = (
        "old_status",
        "new_status",
        "changed_by",
        "note",
        "created_at",
    )
    readonly_fields = ("created_at",)
    can_delete = False


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "customer",
        "service",
        "assigned_technician",
        "status",
        "scheduled_at",
        "created_at",
    )

    list_filter = (
        "status",
        "created_at",
        "service",
    )

    search_fields = (
        "customer__username",
        "customer__email",
        "assigned_technician__user__username",
        "repair_request__title",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    inlines = [
        BookingOfferInline,
        BookingStatusHistoryInline,
    ]

    list_select_related = (
        "customer",
        "service",
        "assigned_technician",
    )


@admin.register(BookingOffer)
class BookingOfferAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "booking",
        "technician",
        "round_number",
        "status",
        "offered_at",
        "expires_at",
        "responded_at",
    )

    list_filter = (
        "status",
        "round_number",
        "offered_at",
    )

    search_fields = (
        "technician__user__username",
        "booking__customer__username",
    )

    readonly_fields = (
        "offered_at",
        "responded_at",
    )

    list_select_related = (
        "booking",
        "technician",
        "technician__user",
    )


@admin.register(BookingStatusHistory)
class BookingStatusHistoryAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "booking",
        "old_status",
        "new_status",
        "changed_by",
        "created_at",
    )

    list_filter = (
        "old_status",
        "new_status",
        "created_at",
    )

    search_fields = (
        "booking__id",
        "changed_by__username",
        "note",
    )

    readonly_fields = ("created_at",)

    list_select_related = (
        "booking",
        "changed_by",
    )

