"""Unit tests of the Flow OS sign-in helpers. None of these need the database."""

from django.core.exceptions import ImproperlyConfigured
from django.test.utils import override_settings

import pytest

from baserow.core.exo_connect.config import (
    ClerkConnectConfig,
    load_clerk_connect_config,
    parse_users,
)
from baserow.core.exo_connect.exceptions import (
    ExoConnectDisabled,
    ExoConnectInvalidToken,
)
from baserow.core.exo_connect.handler import DEFAULT_NEXT, ExoConnectHandler, safe_next
from tests.baserow.core.exo_connect.clerk_tokens import (
    CLERK_USER,
    ISSUER,
    JWKS_URL,
    OTHER_KEY,
    fake_jwks,
    make_token,
)

CONFIG = ClerkConnectConfig(JWKS_URL, ISSUER, {CLERK_USER: "jay@example.com"})


def test_parse_users_normalizes_emails():
    assert parse_users(" user_a = Jay@Example.com ,, user_b=maya@example.com ") == {
        "user_a": "jay@example.com",
        "user_b": "maya@example.com",
    }


@pytest.mark.parametrize(
    "raw", ["jay@example.com", "user_a=", "a=jay@example.com", "user_a=jay"]
)
def test_parse_users_rejects_malformed_pairs(raw):
    with pytest.raises(ImproperlyConfigured):
        parse_users(raw)


def test_load_config_off_when_nothing_is_set():
    assert load_clerk_connect_config("", "", "", "") is None
    assert load_clerk_connect_config(None, None, None, None) is None


@pytest.mark.parametrize(
    "values",
    [
        (JWKS_URL, "", ""),
        ("", ISSUER, "user_a=jay@example.com"),
        (JWKS_URL, ISSUER, ""),
    ],
)
def test_load_config_half_configuration_is_an_error(values):
    with pytest.raises(ImproperlyConfigured):
        load_clerk_connect_config(*values)


def test_load_config_requires_https():
    with pytest.raises(ImproperlyConfigured):
        load_clerk_connect_config(
            "http://clerk.flow.example/jwks", ISSUER, "user_a=jay@example.com"
        )
    with pytest.raises(ImproperlyConfigured):
        load_clerk_connect_config(JWKS_URL, "http://x", "user_a=jay@example.com")


def test_load_config_full():
    config = load_clerk_connect_config(
        JWKS_URL, ISSUER, "user_a=jay@example.com", " https://flow.example , "
    )
    assert config == ClerkConnectConfig(
        JWKS_URL, ISSUER, {"user_a": "jay@example.com"}, ("https://flow.example",)
    )


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("/workspace/1", "/workspace/1"),
        ("/database/1/table/2?x=1#y", "/database/1/table/2?x=1#y"),
        ("", DEFAULT_NEXT),
        (None, DEFAULT_NEXT),
        (123, DEFAULT_NEXT),
        ("workspace/1", DEFAULT_NEXT),
        ("//evil.example/x", DEFAULT_NEXT),
        ("/\\evil.example", DEFAULT_NEXT),
        ("https://evil.example/", DEFAULT_NEXT),
        ("javascript:alert(1)", DEFAULT_NEXT),
        ("/\tevil", DEFAULT_NEXT),
        ("/exo/connect", DEFAULT_NEXT),
        ("/exo/connect/?a=1", DEFAULT_NEXT),
    ],
)
def test_safe_next(raw, expected):
    assert safe_next(raw) == expected


def test_verify_token_accepts_a_valid_token():
    with fake_jwks():
        claims = ExoConnectHandler().verify_token(make_token(), CONFIG)
    assert claims["sub"] == CLERK_USER


@pytest.mark.parametrize(
    "token_kwargs",
    [
        {"key": OTHER_KEY},
        {"iss": "https://someone-else.example"},
        {"exp": 1},
        {"iat": None},
        {"sub": None},
        {"exp": None},
    ],
)
def test_verify_token_refuses_bad_tokens(token_kwargs):
    with fake_jwks(), pytest.raises(ExoConnectInvalidToken):
        ExoConnectHandler().verify_token(make_token(**token_kwargs), CONFIG)


def test_verify_token_refuses_garbage_and_hs256():
    import jwt

    hs256 = jwt.encode(
        {"sub": CLERK_USER, "iss": ISSUER, "iat": 1, "exp": 9999999999},
        "secret",
        algorithm="HS256",
    )
    with fake_jwks():
        for token in ("not-a-jwt", hs256):
            with pytest.raises(ExoConnectInvalidToken):
                ExoConnectHandler().verify_token(token, CONFIG)


def test_verify_token_never_logs_the_token():
    from loguru import logger

    messages = []
    sink = logger.add(messages.append, level="DEBUG")
    token = make_token(key=OTHER_KEY)
    try:
        with fake_jwks(), pytest.raises(ExoConnectInvalidToken):
            ExoConnectHandler().verify_token(token, CONFIG)
    finally:
        logger.remove(sink)
    assert messages
    assert not any(token in str(message) for message in messages)
    assert not any(token.split(".")[1] in str(message) for message in messages)


def test_email_for_claims():
    handler = ExoConnectHandler()
    assert handler.email_for_claims({"sub": CLERK_USER}, CONFIG) == "jay@example.com"
    assert handler.email_for_claims({"sub": "user_other"}, CONFIG) is None
    assert handler.email_for_claims({"sub": 1}, CONFIG) is None

    with_parties = ClerkConnectConfig(
        JWKS_URL, ISSUER, CONFIG.users, ("https://flow.example",)
    )
    assert (
        handler.email_for_claims(
            {"sub": CLERK_USER, "azp": "https://flow.example"}, with_parties
        )
        == "jay@example.com"
    )
    assert (
        handler.email_for_claims(
            {"sub": CLERK_USER, "azp": "https://evil.example"}, with_parties
        )
        is None
    )
    assert handler.email_for_claims({"sub": CLERK_USER}, with_parties) is None


@override_settings(
    EXO_CLERK_JWKS_URL="",
    EXO_CLERK_ISSUER="",
    EXO_CLERK_USERS="",
    EXO_CLERK_AUTHORIZED_PARTIES="",
)
def test_get_config_disabled_by_default():
    with pytest.raises(ExoConnectDisabled):
        ExoConnectHandler().get_config()
