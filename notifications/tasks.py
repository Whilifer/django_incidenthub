import logging
from smtplib import SMTPException

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

from incidents.models import Incident
from users.models import User

logger = logging.getLogger(__name__)


def _send_notification(subject, message, recipients, incident_id):
    recipient_list = list(dict.fromkeys(email for email in recipients if email))

    if not recipient_list:
        logger.info(
            "No recipients for notification. Incident ID: %s",
            incident_id,
        )
        return 0

    sent_count = send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=recipient_list,
        fail_silently=False,
    )

    logger.info(
        "Notification sent. Incident ID: %s. Recipients: %s",
        incident_id,
        sent_count,
    )

    return sent_count


def _get_incident(incident_id, *related_fields):
    try:
        return Incident.objects.select_related(*related_fields).get(pk=incident_id)
    except Incident.DoesNotExist:
        logger.warning(
            "Incident not found. ID: %s",
            incident_id,
        )
        return None


@shared_task(
    autoretry_for=(OSError, SMTPException),
    retry_backoff=True,
    retry_jitter=True,
    retry_kwargs={"max_retries": 3},
)
def send_incident_created_notification(incident_id):
    incident = _get_incident(incident_id, "created_by")

    if incident is None:
        return 0

    recipients = (
        User.objects.filter(
            role=User.Role.ADMIN,
            is_active=True,
        )
        .exclude(pk=incident.created_by_id)
        .exclude(email="")
        .values_list(
            "email",
            flat=True,
        )
    )

    subject = f"[IncidentHub] New incident: {incident.title}"

    message = (
        "A new incident has been created.\n\n"
        f"Title: {incident.title}\n"
        f"Priority: {incident.priority}\n"
        f"Created by: {incident.created_by.username}\n"
        f"Incident ID: {incident.id}"
    )

    return _send_notification(
        subject,
        message,
        recipients,
        incident_id,
    )


@shared_task(
    autoretry_for=(OSError, SMTPException),
    retry_backoff=True,
    retry_jitter=True,
    retry_kwargs={"max_retries": 3},
)
def send_incident_assigned_notification(incident_id, assignee_id):
    incident = _get_incident(incident_id)

    if incident is None:
        return 0

    try:
        assignee = User.objects.get(pk=assignee_id)
    except User.DoesNotExist:
        logger.warning(
            "Assignee not found. User ID: %s",
            assignee_id,
        )
        return 0

    if not assignee.is_active:
        logger.info("Assignee is inactive. User ID: %s", assignee_id)
        return 0

    subject = f"[IncidentHub] Incident assigned: {incident.title}"

    message = (
        "A new incident has been assigned to you.\n\n"
        f"Title: {incident.title}\n"
        f"Priority: {incident.priority}\n"
        f"Status: {incident.status}\n"
        f"Incident ID: {incident.id}"
    )

    return _send_notification(
        subject,
        message,
        [assignee.email],
        incident_id,
    )


@shared_task(
    autoretry_for=(OSError, SMTPException),
    retry_backoff=True,
    retry_jitter=True,
    retry_kwargs={"max_retries": 3},
)
def send_incident_resolved_notification(incident_id):
    incident = _get_incident(
        incident_id,
        "created_by",
        "assignee",
    )

    if incident is None:
        return 0

    if incident.status != Incident.Status.RESOLVED:
        logger.info(
            "Incident is no longer resolved. ID: %s",
            incident_id,
        )
        return 0

    recipients = [incident.created_by.email]

    if incident.assignee and incident.assignee.is_active:
        recipients.append(incident.assignee.email)

    subject = f"[IncidentHub] Incident resolved: {incident.title}"

    message = (
        "An incident has been resolved.\n\n"
        f"Title: {incident.title}\n"
        f"Priority: {incident.priority}\n"
        f"Incident ID: {incident.id}"
    )

    return _send_notification(
        subject,
        message,
        recipients,
        incident_id,
    )
