from rest_framework import serializers

from users.models import User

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

    def validate(self, attrs):
        request = self.context.get("request")

        if (
            self.instance is not None
            and request.user.role == User.Role.OPERATOR
            and "priority" in attrs
            and attrs["priority"] != self.instance.priority
        ):
            raise serializers.ValidationError(
                {"priority": "Only ADMIN can change incident priority."}
            )

        return attrs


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


class IncidentAssignmentSerializer(serializers.Serializer):
    assignee = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(
            role=User.Role.OPERATOR,
            is_active=True,
        ),
        allow_null=True,
    )
