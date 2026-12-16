from smtplib import SMTPException
from unittest.mock import patch

import pytest
from celery.exceptions import Retry

from incidents.models import Incident
from notifications.tasks import (
    send_incident_assigned_notification,
    send_incident_created_notification,
    send_incident_resolved_notification,
)
from users.models import User


@pytest.mark.django_db
def test_created_notification_is_sent_to_active_admins(
    notification_incident,
    notification_admin,
):
    with patch("notifications.tasks.send_mail", return_value=1) as mock_send:
        result = send_incident_created_notification.run(str(notification_incident.id))

    assert result == 1

    mock_send.assert_called_once()

    kwargs = mock_send.call_args.kwargs

    assert kwargs["subject"] == (
        "[IncidentHub] New incident: Payment service unavailable"
    )
    assert kwargs["recipient_list"] == [notification_admin.email]
    assert "Priority: HIGH" in kwargs["message"]
    assert kwargs["fail_silently"] is False


@pytest.mark.django_db
def test_created_notification_is_skipped_without_recipients(
    notification_incident,
):
    # тест проверяет, что система не пытается отправить письмо,
    # когда список получателей пуст
    notification_incident.created_by.role = User.Role.ADMIN
    notification_incident.created_by.save(update_fields=["role"])

    with patch("notifications.tasks.send_mail") as mock_send:
        result = send_incident_created_notification.run(str(notification_incident.id))

    assert result == 0
    mock_send.assert_not_called()


@pytest.mark.django_db
def test_assigned_notification_is_sent_to_assignee(
    notification_incident,
    notification_assignee,
):
    with patch("notifications.tasks.send_mail", return_value=1) as mock_send:
        result = send_incident_assigned_notification.run(
            str(notification_incident.id),
            str(notification_assignee.id),
        )

    assert result == 1

    kwargs = mock_send.call_args.kwargs

    assert kwargs["recipient_list"] == [notification_assignee.email]
    assert kwargs["subject"] == (
        "[IncidentHub] Incident assigned: Payment service unavailable"
    )


@pytest.mark.django_db
def test_assigned_notification_is_skipped_for_inactive_user(
    notification_incident,
    notification_assignee,
):
    notification_assignee.is_active = False
    notification_assignee.save(update_fields=["is_active"])

    with patch("notifications.tasks.send_mail") as mock_send:
        result = send_incident_assigned_notification.run(
            str(notification_incident.id),
            str(notification_assignee.id),
        )

    assert result == 0
    mock_send.assert_not_called()


@pytest.mark.django_db
def test_resolved_notification_is_sent_to_creator_and_assignee(
    notification_incident,
    notification_assignee,
):
    notification_incident.assignee = notification_assignee
    notification_incident.status = Incident.Status.RESOLVED
    notification_incident.save(update_fields=["assignee", "status"])

    with patch("notifications.tasks.send_mail", return_value=1) as mock_send:
        result = send_incident_resolved_notification.run(str(notification_incident.id))

    assert result == 1

    kwargs = mock_send.call_args.kwargs

    assert set(kwargs["recipient_list"]) == {
        notification_incident.created_by.email,
        notification_assignee.email,
    }


@pytest.mark.django_db
def test_resolved_notification_is_skipped_for_unresolved_incident(
    notification_incident,
):
    with patch("notifications.tasks.send_mail") as mock_send:
        result = send_incident_resolved_notification.run(str(notification_incident.id))

    assert result == 0
    mock_send.assert_not_called()


@pytest.mark.django_db
def test_notification_is_skipped_if_incident_does_not_exist():
    missing_id = "00000000-0000-0000-0000-000000000000"

    with patch("notifications.tasks.send_mail") as mock_send:
        result = send_incident_created_notification.run(missing_id)

    assert result == 0
    mock_send.assert_not_called()


@pytest.mark.parametrize(
    "task",
    [
        send_incident_created_notification,
        send_incident_assigned_notification,
        send_incident_resolved_notification,
    ],
)
def test_notification_tasks_have_retry_policy(task):
    assert set(task.autoretry_for) == {OSError, SMTPException}
    assert task.retry_kwargs["max_retries"] == 3
    assert task.retry_backoff is True
    assert task.retry_jitter is True


@pytest.mark.django_db
def test_created_notification_retries_on_smtp_error(
    notification_incident,
    notification_admin,
):
    with patch(
        "notifications.tasks.send_mail",
        side_effect=SMTPException("SMTP unavailable"),
    ):
        with patch.object(
            send_incident_created_notification,
            "retry",
            side_effect=Retry("Retry scheduled"),
        ) as mock_retry:
            with pytest.raises(Retry):
                send_incident_created_notification.run(str(notification_incident.id))

    mock_retry.assert_called_once()
    assert mock_retry.call_args.kwargs["max_retries"] == 3
