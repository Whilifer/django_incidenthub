from rest_framework import serializers

from .models import Incident, IncidentHistory


class IncidentSerializer(serializers.ModelSerializer):
    created_by = serializers.ReadOnlyField(source="created_by.username")
    assignee = serializers.ReadOnlyField(source="assignee.username")

    class Meta:
        model = Incident
        fields = (
            "id",
            "title",
            "description",
            "status",
            "priority",
            "created_by",
            "assignee",
            "response_deadline",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "created_by",
            "assignee",
            "response_deadline",
            "created_at",
            "updated_at",
        )


class IncidentHistorySerializer(serializers.ModelSerializer):
    actor = serializers.ReadOnlyField(source="actor.username")

    class Meta:
        model = IncidentHistory
        fields = (
            "id",
            "actor",
            "action",
            "old_value",
            "new_value",
            "created_at",
        )
        read_only_fields = fields
