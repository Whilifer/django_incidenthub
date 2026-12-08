from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from notifications.tasks import (
    send_incident_assigned_notification,
    send_incident_created_notification,
    send_incident_resolved_notification,
)
from users.models import User

from .models import Incident, IncidentHistory
from .pagination import IncidentPagination
from .permissions import IncidentAccessPermission
from .serializers import (
    IncidentAssignmentSerializer,
    IncidentHistorySerializer,
    IncidentSerializer,
)

SLA_HOURS = {
    Incident.Priority.LOW: 72,
    Incident.Priority.MEDIUM: 24,
    Incident.Priority.HIGH: 8,
    Incident.Priority.CRITICAL: 2,
}


class IncidentViewSet(viewsets.ModelViewSet):
    def get_queryset(self):
        queryset = Incident.objects.select_related(
            "created_by",
            "assignee",
        ).order_by("-created_at", "-id")

        if self.action != "history":
            queryset = queryset.filter(is_deleted=False)

        user = self.request.user

        if not user.is_authenticated:
            return queryset.none()

        if user.role != User.Role.ADMIN:
            queryset = queryset.filter(Q(created_by=user) | Q(assignee=user))

        return queryset

    serializer_class = IncidentSerializer
    permission_classes = [
        IsAuthenticated,
        IncidentAccessPermission,
    ]

    pagination_class = IncidentPagination

    filterset_fields = ["status", "priority"]

    @action(detail=True, methods=["get"], url_path="history")
    def history(self, request, pk=None):
        incident = self.get_object()

        history_entries = incident.history.select_related("actor").all()

        serializer = IncidentHistorySerializer(
            history_entries,
            many=True,
        )

        return Response(serializer.data)

    def perform_create(self, serializer):
        priority = serializer.validated_data.get(
            "priority",
            Incident.Priority.MEDIUM,
        )

        deadline = timezone.now() + timedelta(hours=SLA_HOURS[priority])

        with transaction.atomic():
            incident = serializer.save(
                created_by=self.request.user,
                response_deadline=deadline,
            )

            IncidentHistory.objects.create(
                incident=incident,
                actor=self.request.user,
                action="CREATED",
                old_value=None,
                new_value={
                    "title": incident.title,
                    "priority": incident.priority,
                    "status": incident.status,
                },
            )

            transaction.on_commit(
                lambda: send_incident_created_notification.delay(str(incident.id))
            )

    def perform_update(self, serializer):
        old_data = {
            "title": serializer.instance.title,
            "description": serializer.instance.description,
            "status": serializer.instance.status,
            "priority": serializer.instance.priority,
        }

        with transaction.atomic():
            incident = serializer.save()

            if incident.priority != old_data["priority"]:
                incident.response_deadline = timezone.now() + timedelta(
                    hours=SLA_HOURS[incident.priority]
                )
                incident.save(update_fields=["response_deadline", "updated_at"])

            new_data = {
                "title": incident.title,
                "description": incident.description,
                "status": incident.status,
                "priority": incident.priority,
            }

            changes = {
                key: {
                    "old": old_data[key],
                    "new": new_data[key],
                }
                for key in old_data
                if old_data[key] != new_data[key]
            }

            if changes:
                IncidentHistory.objects.create(
                    incident=incident,
                    actor=self.request.user,
                    action="UPDATED",
                    old_value={key: value["old"] for key, value in changes.items()},
                    new_value={key: value["new"] for key, value in changes.items()},
                )

                if (
                    old_data["status"] != incident.status
                    and incident.status == Incident.Status.RESOLVED
                ):
                    incident_id = str(incident.id)

                    transaction.on_commit(
                        lambda: send_incident_resolved_notification.delay(incident_id)
                    )

    def perform_destroy(self, instance):
        with transaction.atomic():
            IncidentHistory.objects.create(
                incident=instance,
                actor=self.request.user,
                action="DELETED",
                old_value={
                    "title": instance.title,
                    "status": instance.status,
                    "priority": instance.priority,
                },
                new_value=None,
            )

            instance.is_deleted = True
            instance.save(update_fields=["is_deleted", "updated_at"])

    @action(detail=True, methods=["patch"], url_path="assign")
    def assign(self, request, pk=None):
        incident = self.get_object()

        serializer = IncidentAssignmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        new_assignee = serializer.validated_data["assignee"]
        old_assignee = incident.assignee

        if old_assignee == new_assignee:
            return Response(self.get_serializer(incident).data)

        with transaction.atomic():
            incident.assignee = new_assignee
            incident.save(update_fields=["assignee", "updated_at"])

            action_name = "UNASSIGNED" if new_assignee is None else "ASSIGNED"

            IncidentHistory.objects.create(
                incident=incident,
                actor=request.user,
                action=action_name,
                old_value={
                    "assignee": old_assignee.username if old_assignee else None,
                },
                new_value={
                    "assignee": new_assignee.username if new_assignee else None,
                },
            )

            if new_assignee is not None:
                incident_id = str(incident.id)
                assignee_id = str(new_assignee.id)

                transaction.on_commit(
                    lambda: send_incident_assigned_notification.delay(
                        incident_id,
                        assignee_id,
                    )
                )

        return Response(self.get_serializer(incident).data)
