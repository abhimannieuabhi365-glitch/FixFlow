
from rest_framework.permissions import BasePermission


class HasRole(BasePermission):
    """
    Base permission for checking FixFlow user roles.
    """

    allowed_roles = ()

    def has_permission(self, request, view):
        user = request.user

        if not user or not user.is_authenticated:
            return False

        if user.is_superuser:
            return True

        return user.role in self.allowed_roles


class IsCustomer(HasRole):
    allowed_roles = ("CUSTOMER",)


class IsTechnician(HasRole):
    allowed_roles = ("TECHNICIAN",)


class IsSupport(HasRole):
    allowed_roles = ("SUPPORT",)


class IsAdmin(HasRole):
    allowed_roles = ("ADMIN",)


class IsCustomerOrTechnician(HasRole):
    allowed_roles = ("CUSTOMER", "TECHNICIAN")
