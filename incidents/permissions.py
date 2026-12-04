from rest_framework.permissions import BasePermission

from users.models import User


class IsAdminForDestroy(BasePermission):
    # operators cant delete soft incidents

    def has_permission(self, request, view):
        if view.action == "destroy":
            return getattr(request.user, "role", None) == User.Role.ADMIN

        return True
