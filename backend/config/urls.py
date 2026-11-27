
from django.contrib import admin
from django.urls import path, include


urlpatterns = [
    path("admin/", admin.site.urls),

    # Authentication APIs
    path(
        "api/v1/auth/",
        include("accounts.urls"),
    ),

    # Services APIs
    path(
        "api/v1/services/",
        include("services.urls"),
    ),

    # Booking APIs
    path(
        "api/v1/bookings/",
        include("bookings.urls"),
    ),
]
