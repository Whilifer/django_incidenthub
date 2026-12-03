from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from .models import Incident, IncidentHistory
from .serializers import IncidentSerializer

SLA_HOURS = {
    Incident.Priority.LOW: 72,
    Incident.Priority.MEDIUM: 24,
    Incident.Priority.HIGH: 8,
    Incident.Priority.CRITICAL: 2,
}


class IncidentViewSet(viewsets.ModelViewSet):
    queryset = Incident.objects.select_related(
        "created_by",
        "assignee",
    ).filter(is_deleted=False)

    serializer_class = IncidentSerializer
    permission_classes = [IsAuthenticated]

    filterset_fields = ["status", "priority"]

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
