from django.core.cache import cache
from django.shortcuts import reverse
from django.test.utils import override_settings

import pytest
from rest_framework.status import (
    HTTP_200_OK,
    HTTP_400_BAD_REQUEST,
    HTTP_401_UNAUTHORIZED,
    HTTP_403_FORBIDDEN,
    HTTP_404_NOT_FOUND,
    HTTP_429_TOO_MANY_REQUESTS,
)
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from baserow.core.models import UserLogEntry
from tests.baserow.core.exo_connect.clerk_tokens import (
    CLERK_USER,
    ISSUER,
    JWKS_URL,
    OTHER_KEY,
    fake_jwks,
    make_token,
)

CLERK_SETTINGS = {
    "EXO_CLERK_JWKS_URL": JWKS_URL,
    "EXO_CLERK_ISSUER": ISSUER,
    "EXO_CLERK_USERS": f"{CLERK_USER}=Jay@Example.com,user_2maya=maya@example.com",
    "EXO_CLERK_AUTHORIZED_PARTIES": "",
}


@pytest.fixture(autouse=True)
def clear_throttle_cache():
    cache.clear()
    yield
    cache.clear()


def connect(api_client, token, **extra):
    return api_client.post(
        reverse("api:exo_connect:connect"), {"token": token, **extra}, format="json"
    )


@pytest.mark.django_db
@override_settings(**CLERK_SETTINGS)
def test_exo_connect_signs_the_mapped_user_in(api_client, data_fixture):
    data_fixture.create_password_provider()
    user = data_fixture.create_user(email="jay@example.com", is_active=True)
    assert user.last_login is None

    with fake_jwks():
        response = connect(api_client, make_token(), next="/workspace/12")

    assert response.status_code == HTTP_200_OK, response.json()
    body = response.json()
    assert response["Cache-Control"] == "no-store"
    assert body["redirect"] == "/workspace/12"
    assert body["user"]["username"] == "jay@example.com"
    assert body["user"]["id"] == user.id
    assert AccessToken(body["access_token"])["user_id"] == str(user.id) or (
        AccessToken(body["access_token"])["user_id"] == user.id
    )
    assert RefreshToken(body["refresh_token"])
    assert body["user_session"]

    user.refresh_from_db()
    assert user.last_login is not None
    assert UserLogEntry.objects.filter(actor=user, action="SIGNED_IN").exists()


@pytest.mark.django_db
@override_settings(**CLERK_SETTINGS)
def test_exo_connect_matches_the_password_login_payload(api_client, data_fixture):
    data_fixture.create_password_provider()
    data_fixture.create_user(
        email="jay@example.com", password="password", is_active=True
    )
    password_login = api_client.post(
        reverse("api:user:token_auth"),
        {"email": "jay@example.com", "password": "password"},
        format="json",
    ).json()

    with fake_jwks():
        body = connect(api_client, make_token()).json()

    assert set(body) - {"redirect"} == set(password_login)


@pytest.mark.django_db
@override_settings(**CLERK_SETTINGS)
@pytest.mark.parametrize(
    "next_value", [None, "", "//evil.example", "https://evil.example/", "/exo/connect"]
)
def test_exo_connect_unsafe_next_falls_back_to_dashboard(
    api_client, data_fixture, next_value
):
    data_fixture.create_password_provider()
    data_fixture.create_user(email="jay@example.com")
    extra = {} if next_value is None else {"next": next_value}

    with fake_jwks():
        response = connect(api_client, make_token(), **extra)

    assert response.status_code == HTTP_200_OK
    assert response.json()["redirect"] == "/dashboard"


@pytest.mark.django_db
@override_settings(**CLERK_SETTINGS)
@pytest.mark.parametrize(
    "token_kwargs",
    [
        {"key": OTHER_KEY},
        {"iss": "https://someone-else.example"},
        {"exp": 1},
    ],
)
def test_exo_connect_refuses_tokens_that_do_not_verify(
    api_client, data_fixture, token_kwargs
):
    data_fixture.create_password_provider()
    data_fixture.create_user(email="jay@example.com")

    with fake_jwks():
        response = connect(api_client, make_token(**token_kwargs))

    assert response.status_code == HTTP_401_UNAUTHORIZED
    assert response.json()["error"] == "ERROR_EXO_CONNECT_INVALID_TOKEN"
    assert "access_token" not in response.json()


@pytest.mark.django_db
@override_settings(**CLERK_SETTINGS)
def test_exo_connect_refuses_unlisted_clerk_users(api_client, data_fixture):
    data_fixture.create_password_provider()
    data_fixture.create_user(email="jay@example.com")

    with fake_jwks():
        response = connect(api_client, make_token(sub="user_stranger"))

    assert response.status_code == HTTP_403_FORBIDDEN
    assert response.json()["error"] == "ERROR_EXO_CONNECT_USER_NOT_ALLOWED"


@pytest.mark.django_db
@override_settings(
    **{**CLERK_SETTINGS, "EXO_CLERK_AUTHORIZED_PARTIES": "https://flow.example"}
)
def test_exo_connect_refuses_other_authorized_parties(api_client, data_fixture):
    data_fixture.create_password_provider()
    data_fixture.create_user(email="jay@example.com")

    with fake_jwks():
        ok = connect(api_client, make_token())
        refused = connect(api_client, make_token(azp="https://evil.example"))

    assert ok.status_code == HTTP_200_OK
    assert refused.status_code == HTTP_403_FORBIDDEN
    assert refused.json()["error"] == "ERROR_EXO_CONNECT_USER_NOT_ALLOWED"


@pytest.mark.django_db
@override_settings(**CLERK_SETTINGS)
def test_exo_connect_refuses_inactive_and_missing_users(api_client, data_fixture):
    data_fixture.create_password_provider()
    data_fixture.create_user(email="jay@example.com", is_active=False)

    with fake_jwks():
        inactive = connect(api_client, make_token())
        missing = connect(api_client, make_token(sub="user_2maya"))

    for response in (inactive, missing):
        assert response.status_code == HTTP_403_FORBIDDEN
        assert response.json()["error"] == "ERROR_EXO_CONNECT_NO_ACTIVE_USER"


@pytest.mark.django_db
@override_settings(
    EXO_CLERK_JWKS_URL="",
    EXO_CLERK_ISSUER="",
    EXO_CLERK_USERS="",
    EXO_CLERK_AUTHORIZED_PARTIES="",
)
def test_exo_connect_is_off_when_not_configured(api_client, data_fixture):
    data_fixture.create_user(email="jay@example.com")

    with fake_jwks() as client:
        response = connect(api_client, make_token())

    assert response.status_code == HTTP_404_NOT_FOUND
    assert response.json()["error"] == "ERROR_EXO_CONNECT_DISABLED"
    client.assert_not_called()


@pytest.mark.django_db
@override_settings(**CLERK_SETTINGS)
def test_exo_connect_requires_a_token(api_client):
    response = api_client.post(reverse("api:exo_connect:connect"), {}, format="json")
    assert response.status_code == HTTP_400_BAD_REQUEST
    assert response.json()["error"] == "ERROR_REQUEST_BODY_VALIDATION"


@pytest.mark.django_db
@override_settings(**CLERK_SETTINGS)
def test_exo_connect_ignores_an_existing_session(api_client, data_fixture):
    data_fixture.create_password_provider()
    data_fixture.create_user(email="jay@example.com")
    _, other_token = data_fixture.create_user_and_token(email="other@example.com")

    with fake_jwks():
        response = api_client.post(
            reverse("api:exo_connect:connect"),
            {"token": make_token(sub="user_stranger")},
            format="json",
            HTTP_AUTHORIZATION=f"JWT {other_token}",
        )

    assert response.status_code == HTTP_403_FORBIDDEN


@pytest.mark.django_db
@override_settings(**CLERK_SETTINGS)
def test_exo_connect_is_rate_limited(api_client, data_fixture):
    with fake_jwks():
        statuses = [
            connect(api_client, make_token(key=OTHER_KEY)).status_code
            for _ in range(31)
        ]

    assert statuses[:30] == [HTTP_401_UNAUTHORIZED] * 30
    assert statuses[30] == HTTP_429_TOO_MANY_REQUESTS
