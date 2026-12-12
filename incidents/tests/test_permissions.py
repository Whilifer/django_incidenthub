import pytest

from incidents.models import Incident, IncidentHistory


@pytest.mark.django_db
def test_operator_cannot_retrieve_unrelated_incident(
    api_client,
    second_operator,
    incident,
):
    api_client.force_authenticate(user=second_operator)

    response = api_client.get(f"/api/incidents/{incident.id}/")

    assert response.status_code == 404


@pytest.mark.django_db
def test_operator_cannot_see_unrelated_incidents_in_list(
    api_client,
    operator,
    second_operator,
    incident,
):
    api_client.force_authenticate(user=operator)

    response = api_client.get("/api/incidents/")

    assert response.status_code == 200
    assert response.data["count"] == 1

    Incident.objects.create(
        title="Another operator incident",
        created_by=second_operator,
        response_deadline=incident.response_deadline,
    )

    response = api_client.get("/api/incidents/")

    assert response.data["count"] == 1


@pytest.mark.django_db
def test_operator_can_access_assigned_incident(
    api_client,
    operator,
    second_operator,
    incident,
):
    incident.created_by = second_operator
    incident.assignee = operator
    incident.save(update_fields=["created_by", "assignee"])

    api_client.force_authenticate(user=operator)

    response = api_client.get(f"/api/incidents/{incident.id}/")

    assert response.status_code == 200
    assert response.data["id"] == str(incident.id)


@pytest.mark.django_db
def test_operator_cannot_delete_incident(
    api_client,
    operator,
    incident,
):
    api_client.force_authenticate(user=operator)

    response = api_client.delete(f"/api/incidents/{incident.id}/")

    assert response.status_code == 403

    incident.refresh_from_db()

    assert incident.is_deleted is False

    assert not IncidentHistory.objects.filter(
        incident=incident,
        action="DELETED",
    ).exists()


@pytest.mark.django_db
def test_operator_cannot_assign_incident(
    api_client,
    operator,
    second_operator,
    incident,
):
    api_client.force_authenticate(user=operator)

    response = api_client.patch(
        f"/api/incidents/{incident.id}/assign/",
        {"assignee": str(second_operator.id)},
        format="json",
    )

    assert response.status_code == 403

    incident.refresh_from_db()

    assert incident.assignee is None


@pytest.mark.django_db
def test_admin_can_assign_operator(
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

    incident.refresh_from_db()

    assert incident.assignee == second_operator

    history = IncidentHistory.objects.get(
        incident=incident,
        action="ASSIGNED",
    )

    assert history.actor == admin_user
    assert history.old_value == {"assignee": None}
    assert history.new_value == {
        "assignee": second_operator.username,
    }


@pytest.mark.django_db
def test_admin_cannot_assign_another_admin(
    api_client,
    admin_user,
    incident,
):
    another_admin = type(admin_user).objects.create_user(
        username="another_admin",
        email="another_admin@example.com",
        password="StrongPassword123!",
        role=type(admin_user).Role.ADMIN,
    )

    api_client.force_authenticate(user=admin_user)

    response = api_client.patch(
        f"/api/incidents/{incident.id}/assign/",
        {"assignee": str(another_admin.id)},
        format="json",
    )

    assert response.status_code == 400

    incident.refresh_from_db()

    assert incident.assignee is None


@pytest.mark.django_db
def test_admin_can_soft_delete_and_history_is_preserved(
    api_client,
    admin_user,
    operator,
    incident,
):
    api_client.force_authenticate(user=admin_user)

    response = api_client.delete(f"/api/incidents/{incident.id}/")

    assert response.status_code == 204

    incident.refresh_from_db()

    assert incident.is_deleted is True

    deletion_history = IncidentHistory.objects.get(
        incident=incident,
        action="DELETED",
    )

    assert deletion_history.actor == admin_user

    # история удалённого инцидента доступна его автору
    api_client.force_authenticate(user=operator)

    response = api_client.get(f"/api/incidents/{incident.id}/history/")

    assert response.status_code == 200
    assert any(item["action"] == "DELETED" for item in response.data)
