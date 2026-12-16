from datetime import timedelta

import pytest
from django.utils import timezone

from incidents.models import Incident
from users.models import User


@pytest.fixture
def notification_creator(db):
    return User.objects.create_user(
        username="notification_creator",
        email="creator@example.com",
        password="StrongPassword123!",
    )


@pytest.fixture
def notification_admin(db):
    return User.objects.create_user(
        username="notification_admin",
        email="admin@example.com",
        password="StrongPassword123!",
        role=User.Role.ADMIN,
    )


@pytest.fixture
def notification_assignee(db):
    return User.objects.create_user(
        username="notification_assignee",
        email="assignee@example.com",
        password="StrongPassword123!",
    )


@pytest.fixture
def notification_incident(db, notification_creator):
    return Incident.objects.create(
        title="Payment service unavailable",
        description="Payment processing is not working",
        priority=Incident.Priority.HIGH,
        created_by=notification_creator,
        response_deadline=timezone.now() + timedelta(hours=8),
    )
