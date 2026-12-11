import pytest
from rest_framework.test import APIClient

from users.models import User


@pytest.mark.django_db
def test_registration_creates_operator():
    client = APIClient()

    payload = {
        "username": "new_operator",
        "email": "new_operator@example.com",
        "password": "StrongPassword123!",
    }

    response = client.post(
        "/api/auth/register/",
        payload,
        format="json",
    )

    assert response.status_code == 201

    user = User.objects.get(username="new_operator")

    assert user.email == "new_operator@example.com"
    assert user.role == User.Role.OPERATOR
    assert user.check_password("StrongPassword123!")

    assert "password" not in response.data
    assert "role" not in response.data


@pytest.mark.django_db
def test_registration_cannot_assign_admin_role():
    # клиент пытается передать привилегированные поля.
    # регистрация не предоставляет эти привилегии
    # и пользователь всё равно создаётся обычным оператором
    client = APIClient()

    payload = {
        "username": "malicious_user",
        "email": "malicious@example.com",
        "password": "StrongPassword123!",
        "role": "ADMIN",
        "is_staff": True,
        "is_superuser": True,
    }

    response = client.post(
        "/api/auth/register/",
        payload,
        format="json",
    )

    assert response.status_code == 201

    user = User.objects.get(username="malicious_user")

    assert user.role == User.Role.OPERATOR
    assert user.is_staff is False
    assert user.is_superuser is False
