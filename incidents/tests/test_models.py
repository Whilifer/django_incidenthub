from datetime import timedelta

import pytest
from django.utils import timezone

from incidents.models import Incident
from users.models import User


@pytest.mark.django_db
def test_incident_creation():
    user = User.objects.create_user(
        username="test_op",
        email="test@example.com",
        password="StrongPassword123!",
    )

    deadline = timezone.now() + timedelta(hours=2)

    incident = Incident.objects.create(
        title="Payment service unavailable",
        description="Payment processing is not working",
        priority=Incident.Priority.CRITICAL,
        created_by=user,
        response_deadline=deadline,
    )

    assert incident.title == "Payment service unavailable"
    assert incident.status == Incident.Status.OPEN
    assert incident.priority == Incident.Priority.CRITICAL
    assert incident.created_by == user
    assert incident.assignee is None
    assert incident.is_deleted is False
