from datetime import timedelta

import pytest
from django.utils import timezone

from incidents.models import Incident, IncidentHistory


@pytest.mark.django_db
def test_operator_can_create_incident(api_client, operator):
    api_client.force_authenticate(user=operator)

    payload = {
        "title": "Payment service unavailable",
        "description": "Payment processing is not working",
        "priority": "CRITICAL",
    }

    request_started_at = timezone.now()

    response = api_client.post(
        "/api/incidents/",
        payload,
        format="json",
    )

    assert response.status_code == 201

    created_incident = Incident.objects.get(id=response.data["id"])

    assert created_incident.created_by == operator
    assert created_incident.status == Incident.Status.OPEN
    assert created_incident.priority == Incident.Priority.CRITICAL
    assert created_incident.assignee is None

    assert (
        request_started_at + timedelta(hours=2)
        <= created_incident.response_deadline
        <= timezone.now() + timedelta(hours=2)
    )

    history = IncidentHistory.objects.get(
        incident=created_incident,
        action="CREATED",
    )

    assert history.actor == operator


@pytest.mark.django_db
def test_operator_can_list_incidents(api_client, operator):
    api_client.force_authenticate(user=operator)

    for index in range(12):
        Incident.objects.create(
            title=f"Incident {index}",
            created_by=operator,
            response_deadline=timezone.now() + timedelta(hours=24),
        )

    response = api_client.get("/api/incidents/")

    assert response.status_code == 200
    assert response.data["count"] == 12
    assert len(response.data["results"]) == 10
    assert response.data["next"] is not None
    assert response.data["previous"] is None


@pytest.mark.django_db
def test_operator_can_retrieve_own_incident(
    api_client,
    operator,
    incident,
):
    api_client.force_authenticate(user=operator)

    response = api_client.get(f"/api/incidents/{incident.id}/")

    assert response.status_code == 200
    assert response.data["id"] == str(incident.id)
    assert response.data["title"] == incident.title


@pytest.mark.django_db
def test_operator_can_update_own_incident(
    api_client,
    operator,
    incident,
):
    api_client.force_authenticate(user=operator)

    response = api_client.patch(
        f"/api/incidents/{incident.id}/",
        {"status": "IN_PROGRESS"},
        format="json",
    )

    assert response.status_code == 200

    incident.refresh_from_db()

    assert incident.status == Incident.Status.IN_PROGRESS

    history = IncidentHistory.objects.get(
        incident=incident,
        action="UPDATED",
    )

    assert history.old_value == {
        "status": Incident.Status.OPEN,
    }

    assert history.new_value == {
        "status": Incident.Status.IN_PROGRESS,
    }


@pytest.mark.django_db
def test_operator_cannot_change_priority(
    api_client,
    operator,
    incident,
):
    api_client.force_authenticate(user=operator)

    response = api_client.patch(
        f"/api/incidents/{incident.id}/",
        {"priority": "CRITICAL"},
        format="json",
    )

    assert response.status_code == 400

    incident.refresh_from_db()

    assert incident.priority == Incident.Priority.MEDIUM


@pytest.mark.django_db
def test_incident_filtering(api_client, operator):
    api_client.force_authenticate(user=operator)

    Incident.objects.create(
        title="Critical incident",
        priority=Incident.Priority.CRITICAL,
        created_by=operator,
        response_deadline=timezone.now() + timedelta(hours=2),
    )

    Incident.objects.create(
        title="Low priority incident",
        priority=Incident.Priority.LOW,
        created_by=operator,
        response_deadline=timezone.now() + timedelta(hours=72),
    )

    response = api_client.get("/api/incidents/?status=OPEN&priority=CRITICAL")

    assert response.status_code == 200
    assert response.data["count"] == 1
    assert response.data["results"][0]["priority"] == "CRITICAL"
