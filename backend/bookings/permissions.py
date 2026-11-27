
from rest_framework.permissions import BasePermission


class IsCustomer(BasePermission):
    """Allow access only to authenticated customers."""

    message = "Only customers can access this resource."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == "CUSTOMER"
        )


class IsTechnician(BasePermission):
    """Allow access only to authenticated technicians."""

    message = "Only technicians can access this resource."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == "TECHNICIAN"
        )


class IsSupport(BasePermission):
    """Allow access only to support staff."""

    message = "Only support staff can access this resource."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == "SUPPORT"
        )


class IsFixFlowAdmin(BasePermission):
    """Allow access only to users with the ADMIN role."""

    message = "Only administrators can access this resource."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == "ADMIN"
        )


class IsSupportOrAdmin(BasePermission):
    """Allow access to support staff and administrators."""

    message = "Only support staff or administrators can access this resource."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role in ("SUPPORT", "ADMIN")
        )
