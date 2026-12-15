import pytest

from incidents.models import Incident, IncidentHistory


@pytest.mark.django_db
def test_incident_creation_is_recorded_in_history(
    api_client,
    operator,
):
    api_client.force_authenticate(user=operator)

    response = api_client.post(
        "/api/incidents/",
        {
            "title": "Payment service unavailable",
            "description": "Payment processing is not working",
            "priority": "CRITICAL",
        },
        format="json",
    )

    assert response.status_code == 201

    incident = Incident.objects.get(id=response.data["id"])

    history = IncidentHistory.objects.get(
        incident=incident,
        action="CREATED",
    )

    assert history.actor == operator
    assert history.old_value is None
    assert history.new_value == {
        "title": "Payment service unavailable",
        "priority": "CRITICAL",
        "status": "OPEN",
    }


@pytest.mark.django_db
def test_incident_update_is_recorded_in_history(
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

    history = IncidentHistory.objects.get(
        incident=incident,
        action="UPDATED",
    )

    assert history.actor == operator
    assert history.old_value == {
        "status": "OPEN",
    }
    assert history.new_value == {
        "status": "IN_PROGRESS",
    }


@pytest.mark.django_db
def test_assignment_is_recorded_in_history(
    api_client,
    admin_user,
    second_operator,
    incident,
):
    api_client.force_authenticate(user=admin_user)

    response = api_client.patch(
        f"/api/incidents/{incident.id}/assign/",
        {"assignee": str(second_operator.id)},
        format="json",
    )

    assert response.status_code == 200

    history = IncidentHistory.objects.get(
        incident=incident,
        action="ASSIGNED",
    )

    assert history.actor == admin_user
    assert history.old_value == {
        "assignee": None,
    }
    assert history.new_value == {
        "assignee": second_operator.username,
    }


@pytest.mark.django_db
def test_soft_delete_preserves_history(
    api_client,
    operator,
    admin_user,
):
    api_client.force_authenticate(user=operator)

    create_response = api_client.post(
        "/api/incidents/",
        {
            "title": "Incident for deletion",
            "description": "Testing soft delete",
            "priority": "HIGH",
        },
        format="json",
    )

    assert create_response.status_code == 201

    incident_id = create_response.data["id"]

    # только администратор может удалить инцидент (пометить как удаленный)
    api_client.force_authenticate(user=admin_user)

    delete_response = api_client.delete(f"/api/incidents/{incident_id}/")

    assert delete_response.status_code == 204

    incident = Incident.objects.get(id=incident_id)

    assert incident.is_deleted is True

    history_entries = IncidentHistory.objects.filter(
        incident=incident,
    )

    assert history_entries.count() == 2

    assert history_entries.filter(action="CREATED").exists()
    assert history_entries.filter(action="DELETED").exists()

    # обычный GET удалённого инцидента должен вернуть 404
    response = api_client.get(f"/api/incidents/{incident_id}/")

    assert response.status_code == 404

    # автор всё ещё может просматривать историю своего инцидента
    api_client.force_authenticate(user=operator)

    response = api_client.get(f"/api/incidents/{incident_id}/history/")

    assert response.status_code == 200

    actions = [item["action"] for item in response.data]

    assert actions == ["CREATED", "DELETED"]
