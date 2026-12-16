from unittest.mock import patch

import pytest
from django.db import transaction
from django.test import TestCase

from incidents.models import Incident


@pytest.mark.django_db
def test_created_notification_is_dispatched_after_commit(
    api_client,
    operator,
):
    api_client.force_authenticate(user=operator)

    with patch(
        "incidents.views.send_incident_created_notification.delay"
    ) as mock_delay:
        with TestCase.captureOnCommitCallbacks(execute=True) as callbacks:
            response = api_client.post(
                "/api/incidents/",
                {
                    "title": "Notification dispatch test",
                    "description": "Testing on_commit",
                    "priority": "HIGH",
                },
                format="json",
            )

        assert response.status_code == 201
        assert len(callbacks) == 1

        mock_delay.assert_called_once_with(str(response.data["id"]))


@pytest.mark.django_db
def test_assignment_notification_is_dispatched_after_commit(
    api_client,
    admin_user,
    second_operator,
    incident,
):
    api_client.force_authenticate(user=admin_user)

    with patch(
        "incidents.views.send_incident_assigned_notification.delay"
    ) as mock_delay:
        with TestCase.captureOnCommitCallbacks(execute=True) as callbacks:
            response = api_client.patch(
                f"/api/incidents/{incident.id}/assign/",
                {"assignee": str(second_operator.id)},
                format="json",
            )

        assert response.status_code == 200
        assert len(callbacks) == 1

        mock_delay.assert_called_once_with(
            str(incident.id),
            str(second_operator.id),
        )


@pytest.mark.django_db
def test_resolved_notification_is_dispatched_after_commit(
    api_client,
    operator,
    incident,
):
    api_client.force_authenticate(user=operator)

    with patch(
        "incidents.views.send_incident_resolved_notification.delay"
    ) as mock_delay:
        with TestCase.captureOnCommitCallbacks(execute=True) as callbacks:
            response = api_client.patch(
                f"/api/incidents/{incident.id}/",
                {"status": "RESOLVED"},
                format="json",
            )

        assert response.status_code == 200
        assert len(callbacks) == 1

        mock_delay.assert_called_once_with(str(incident.id))


@pytest.mark.django_db
def test_unassignment_does_not_dispatch_notification(
    api_client,
    admin_user,
    second_operator,
    incident,
):
    incident.assignee = second_operator
    incident.save(update_fields=["assignee"])

    api_client.force_authenticate(user=admin_user)

    with patch(
        "incidents.views.send_incident_assigned_notification.delay"
    ) as mock_delay:
        with TestCase.captureOnCommitCallbacks(execute=True) as callbacks:
            response = api_client.patch(
                f"/api/incidents/{incident.id}/assign/",
                {"assignee": None},
                format="json",
            )

        assert response.status_code == 200
        assert len(callbacks) == 0
        mock_delay.assert_not_called()


@pytest.mark.django_db(transaction=True)
def test_created_notification_is_not_dispatched_after_rollback(
    api_client,
    operator,
):
    api_client.force_authenticate(user=operator)

    with patch(
        "incidents.views.send_incident_created_notification.delay"
    ) as mock_delay:
        with pytest.raises(RuntimeError):
            with transaction.atomic():
                response = api_client.post(
                    "/api/incidents/",
                    {
                        "title": "Incident rollback test",
                        "description": "This incident must be rolled back",
                        "priority": "HIGH",
                    },
                    format="json",
                )

                assert response.status_code == 201

                incident_id = response.data["id"]

                raise RuntimeError("Simulating transaction rollback")

        mock_delay.assert_not_called()

    assert not Incident.objects.filter(pk=incident_id).exists()
