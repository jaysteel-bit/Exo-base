"""A fake Clerk instance for the Flow OS sign-in tests: an RSA key pair and tokens."""

import time
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

ISSUER = "https://clerk.flow.example"
JWKS_URL = "https://clerk.flow.example/.well-known/jwks.json"
CLERK_USER = "user_2abcJay"

SIGNING_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def make_token(key=SIGNING_KEY, **overrides):
    now = int(time.time())
    claims = {
        "sub": CLERK_USER,
        "iss": ISSUER,
        "iat": now,
        "nbf": now,
        "exp": now + 60,
        "azp": "https://flow.example",
    }
    claims.update(overrides)
    claims = {k: v for k, v in claims.items() if v is not None}
    return jwt.encode(claims, key, algorithm="RS256", headers={"kid": "test"})


@contextmanager
def fake_jwks(public_key=None):
    """Answers the JWKS lookup with our public key instead of calling Clerk."""

    public_key = public_key or SIGNING_KEY.public_key()

    class FakeClient:
        def get_signing_key_from_jwt(self, token):
            jwt.get_unverified_header(token)  # malformed tokens fail like PyJWT's
            return SimpleNamespace(key=public_key)

    with patch(
        "baserow.core.exo_connect.handler._jwks_client",
        return_value=FakeClient(),
    ) as client:
        yield client
