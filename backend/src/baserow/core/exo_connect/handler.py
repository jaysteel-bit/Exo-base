from functools import lru_cache
from typing import Any, Dict, Mapping, Optional
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth.models import AbstractUser

import jwt
from loguru import logger

from baserow.core.user.exceptions import UserNotFound
from baserow.core.user.handler import UserHandler

from .config import ClerkConnectConfig, load_clerk_connect_config
from .exceptions import (
    ExoConnectDisabled,
    ExoConnectInvalidToken,
    ExoConnectNoActiveUser,
    ExoConnectUserNotAllowed,
)

DEFAULT_NEXT = "/dashboard"
CONNECT_PATH = "/exo/connect"
LEEWAY_SECONDS = 5
JWKS_CACHE_SECONDS = 300
JWKS_TIMEOUT_SECONDS = 10


@lru_cache(maxsize=4)
def _jwks_client(jwks_url: str) -> jwt.PyJWKClient:
    # One client per URL for the life of the process, so the signing keys are
    # cached between sign-ins instead of fetched every time.
    return jwt.PyJWKClient(
        jwks_url,
        cache_keys=True,
        lifespan=JWKS_CACHE_SECONDS,
        timeout=JWKS_TIMEOUT_SECONDS,
    )


def safe_next(raw: Any) -> str:
    """
    A same-site path to continue to after signing in. Anything that could leave
    the site, or loop back to the sign-in page, falls back to the dashboard.

    :param raw: The `next` value the client sent.
    :return: A path that starts with a single `/`.
    """

    if (
        not isinstance(raw, str)
        or not raw.startswith("/")
        or raw.startswith("//")
        or "\\" in raw
        or any(ord(char) < 32 for char in raw)
    ):
        return DEFAULT_NEXT
    parts = urlsplit(raw)
    if parts.scheme or parts.netloc or parts.path.rstrip("/") == CONNECT_PATH:
        return DEFAULT_NEXT
    return raw


class ExoConnectHandler:
    """
    Trades a Clerk session token from Flow OS for a Baserow session.

    1. The token is verified against the Clerk instance (RS256, JWKS, issuer,
       optional `azp` allow-list, required `exp`, `iat`, `iss` and `sub`).
    2. The Clerk user id is mapped to an Exo Base user through EXO_CLERK_USERS,
       so only people listed there get in.
    3. The caller signs that user in through the same path as the password login.

    Nothing here logs the token.
    """

    def get_config(self) -> ClerkConnectConfig:
        """
        :raises ExoConnectDisabled: When the sign-in is not configured.
        :return: The configuration read from the Django settings.
        """

        config = load_clerk_connect_config(
            settings.EXO_CLERK_JWKS_URL,
            settings.EXO_CLERK_ISSUER,
            settings.EXO_CLERK_USERS,
            settings.EXO_CLERK_AUTHORIZED_PARTIES,
        )
        if config is None:
            raise ExoConnectDisabled()
        return config

    def verify_token(self, token: str, config: ClerkConnectConfig) -> Dict[str, Any]:
        """
        Verifies a Clerk session token.

        :raises ExoConnectInvalidToken: On any verification failure, including a
            JWKS endpoint that can't be reached.
        :return: The verified claims.
        """

        try:
            key = _jwks_client(config.jwks_url).get_signing_key_from_jwt(token).key
            return jwt.decode(
                token,
                key,
                algorithms=["RS256"],
                issuer=config.issuer,
                leeway=LEEWAY_SECONDS,
                options={
                    "require": ["exp", "iat", "iss", "sub"],
                    "verify_aud": False,
                },
            )
        except Exception as error:
            # Every failure gets the same answer. Only the error type is logged,
            # because some messages repeat parts of the token.
            logger.info("Flow OS sign-in refused a token: {}", type(error).__name__)
            raise ExoConnectInvalidToken() from None

    def email_for_claims(
        self, claims: Mapping[str, Any], config: ClerkConnectConfig
    ) -> Optional[str]:
        """
        :return: The Exo Base email a verified token stands for, or None when this
            Clerk user is not allowed in.
        """

        sub = claims.get("sub")
        if not isinstance(sub, str):
            return None
        if (
            config.authorized_parties
            and claims.get("azp") not in config.authorized_parties
        ):
            return None
        return config.users.get(sub)

    def get_user_for_token(self, token: str) -> AbstractUser:
        """
        Verifies the token and returns the active Exo Base user it maps to.

        :raises ExoConnectDisabled: When the sign-in is not configured.
        :raises ExoConnectInvalidToken: When the token can't be verified.
        :raises ExoConnectUserNotAllowed: When the Clerk user isn't listed.
        :raises ExoConnectNoActiveUser: When the listed user doesn't exist or has
            been deactivated.
        """

        config = self.get_config()
        claims = self.verify_token(token, config)
        email = self.email_for_claims(claims, config)
        if email is None:
            raise ExoConnectUserNotAllowed()
        try:
            return UserHandler().get_active_user(email=email)
        except UserNotFound:
            raise ExoConnectNoActiveUser() from None
