from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from incidents.models import Incident
from users.models import User


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def operator(db):
    return User.objects.create_user(
        username="test_operator",
        email="operator@example.com",
        password="StrongPassword123!",
    )


@pytest.fixture
def second_operator(db):
    return User.objects.create_user(
        username="second_operator",
        email="second@example.com",
        password="StrongPassword123!",
    )


@pytest.fixture
def admin_user(db):
    return User.objects.create_user(
        username="test_admin",
        email="admin@example.com",
        password="StrongPassword123!",
        role=User.Role.ADMIN,
    )


@pytest.fixture
def incident(db, operator):
    return Incident.objects.create(
        title="Payment service unavailable",
        description="Payment processing is not working",
        priority=Incident.Priority.MEDIUM,
        created_by=operator,
        response_deadline=timezone.now() + timedelta(hours=24),
    )
