from datetime import timedelta

import pytest
from django.utils import timezone

from incidents.models import Incident


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("priority", "expected_hours"),
    [
        (Incident.Priority.LOW, 72),
        (Incident.Priority.MEDIUM, 24),
        (Incident.Priority.HIGH, 8),
        (Incident.Priority.CRITICAL, 2),
    ],
)
def test_sla_deadline_on_creation(
    api_client,
    operator,
    priority,
    expected_hours,
):
    api_client.force_authenticate(user=operator)

    started_at = timezone.now()

    response = api_client.post(
        "/api/incidents/",
        {
            "title": f"Incident with priority {priority}",
            "description": "Testing SLA calculation",
            "priority": priority,
        },
        format="json",
    )

    finished_at = timezone.now()

    assert response.status_code == 201

    incident = Incident.objects.get(id=response.data["id"])

    calculated_start = incident.response_deadline - timedelta(hours=expected_hours)

    assert started_at <= calculated_start <= finished_at


@pytest.mark.django_db
def test_default_priority_uses_medium_sla(
    api_client,
    operator,
):
    api_client.force_authenticate(user=operator)

    started_at = timezone.now()

    response = api_client.post(
        "/api/incidents/",
        {
            "title": "Incident without explicit priority",
            "description": "Testing default priority",
        },
        format="json",
    )

    finished_at = timezone.now()

    assert response.status_code == 201

    incident = Incident.objects.get(id=response.data["id"])

    assert incident.priority == Incident.Priority.MEDIUM

    calculated_start = incident.response_deadline - timedelta(hours=24)

    assert started_at <= calculated_start <= finished_at


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("new_priority", "expected_hours"),
    [
        (Incident.Priority.LOW, 72),
        (Incident.Priority.MEDIUM, 24),
        (Incident.Priority.HIGH, 8),
        (Incident.Priority.CRITICAL, 2),
    ],
)
def test_sla_recalculated_when_priority_changes(
    api_client,
    admin_user,
    incident,
    new_priority,
    expected_hours,
):
    api_client.force_authenticate(user=admin_user)

    # устанавливаем начальный приоритет который отличнается от целевого
    old_priority = (
        Incident.Priority.HIGH
        if new_priority != Incident.Priority.HIGH
        else Incident.Priority.MEDIUM
    )

    incident.priority = old_priority
    incident.save(update_fields=["priority"])

    started_at = timezone.now()

    response = api_client.patch(
        f"/api/incidents/{incident.id}/",
        {"priority": new_priority},
        format="json",
    )

    finished_at = timezone.now()

    assert response.status_code == 200

    incident.refresh_from_db()

    assert incident.priority == new_priority

    calculated_start = incident.response_deadline - timedelta(hours=expected_hours)

    assert started_at <= calculated_start <= finished_at
