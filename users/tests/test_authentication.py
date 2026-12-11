import pytest
from rest_framework.test import APIClient

from users.models import User


@pytest.mark.django_db
def test_obtain_jwt_tokens():
    User.objects.create_user(
        username="auth_operator",
        email="auth@example.com",
        password="StrongPassword123!",
    )

    client = APIClient()

    response = client.post(
        "/api/auth/token/",
        {
            "username": "auth_operator",
            "password": "StrongPassword123!",
        },
        format="json",
    )

    assert response.status_code == 200
    assert "access" in response.data
    assert "refresh" in response.data


@pytest.mark.django_db
def test_authenticated_user_can_get_profile():
    user = User.objects.create_user(
        username="profile_operator",
        email="profile@example.com",
        password="StrongPassword123!",
    )

    client = APIClient()

    token_response = client.post(
        "/api/auth/token/",
        {
            "username": "profile_operator",
            "password": "StrongPassword123!",
        },
        format="json",
    )

    access_token = token_response.data["access"]

    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")

    response = client.get("/api/auth/me/")

    assert response.status_code == 200
    assert response.data["id"] == str(user.id)
    assert response.data["username"] == user.username
    assert response.data["email"] == user.email
    assert response.data["role"] == User.Role.OPERATOR


@pytest.mark.django_db
def test_unauthenticated_user_cannot_get_profile():
    client = APIClient()

    response = client.get("/api/auth/me/")

    assert response.status_code == 401
