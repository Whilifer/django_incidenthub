from rest_framework.permissions import BasePermission

from users.models import User


class IncidentAccessPermission(BasePermission):
    # operators cant delete soft incidents
    def has_permission(self, request, view):
        if view.action in ("destroy", "assign"):
            return request.user.role == User.Role.ADMIN

        return True

    def has_object_permission(self, request, view, obj):
        user = request.user

        if user.role == User.Role.ADMIN:
            return True

        if view.action in ("retrieve", "history"):
            return obj.created_by_id == user.id or obj.assignee_id == user.id

        if view.action in ("update", "partial_update"):
            is_assigned_to_user = obj.assignee_id == user.id

            is_created_by_user_and_unassigned = (
                obj.created_by_id == user.id and obj.assignee_id is None
            )

            return is_assigned_to_user or is_created_by_user_and_unassigned

        return False
