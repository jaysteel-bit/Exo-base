"""
Settings of the Flow OS sign-in: Flow OS hands Exo Base a Clerk session token and
gets a normal Baserow session back, so a team member never types a Baserow
password inside Flow OS.

This module is deliberately free of Django settings access so that
`baserow.config.settings.base` can call it while the settings load, and a half
configuration stops the server from starting instead of failing on first use.
"""

import unicodedata
from dataclasses import dataclass
from typing import Dict, Optional, Tuple
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured

ENV_NAMES = ("EXO_CLERK_JWKS_URL", "EXO_CLERK_ISSUER", "EXO_CLERK_USERS")


@dataclass(frozen=True)
class ClerkConnectConfig:
    jwks_url: str
    issuer: str
    # Clerk user id (`sub`) -> normalized Baserow user email.
    users: Dict[str, str]
    # Allowed `azp` claims. Empty means any.
    authorized_parties: Tuple[str, ...] = ()


def parse_users(raw: str) -> Dict[str, str]:
    """
    Parses `user_abc=jay@example.com,user_def=maya@example.com`. A malformed pair is
    an error, not skipped, so a typo never silently locks someone out or in.

    :param raw: The raw EXO_CLERK_USERS value.
    :raises ImproperlyConfigured: When a pair is malformed.
    :return: A dict mapping the Clerk user id to the normalized email address.
    """

    users = {}
    for pair in raw.split(","):
        if not pair.strip():
            continue
        clerk_id, _, email = pair.partition("=")
        clerk_id, email = clerk_id.strip(), email.strip()
        if not clerk_id.startswith("user_") or "@" not in email:
            raise ImproperlyConfigured(
                "EXO_CLERK_USERS must be user_<clerk id>=<Exo Base user email> "
                "pairs, comma-separated."
            )
        # Same normalization as `normalize_email_address`, which can't be
        # imported while the settings load.
        users[clerk_id] = unicodedata.normalize("NFKC", email).strip().lower()
    return users


def load_clerk_connect_config(
    jwks_url: str, issuer: str, users: str, authorized_parties: str = ""
) -> Optional[ClerkConnectConfig]:
    """
    Builds the Flow OS sign-in configuration from the raw setting values.

    :return: The configuration, or None when the sign-in is off because none of
        the required values are set.
    :raises ImproperlyConfigured: When only some of the required values are set,
        a URL is not https, or EXO_CLERK_USERS is malformed.
    """

    values = [(v or "").strip() for v in (jwks_url, issuer, users)]
    if not any(values):
        return None
    if not all(values):
        raise ImproperlyConfigured(
            "Flow OS sign-in for Exo Base: set all of "
            + ", ".join(ENV_NAMES)
            + ", or none of them."
        )
    jwks_url, issuer, users = values
    for name, url in (("EXO_CLERK_JWKS_URL", jwks_url), ("EXO_CLERK_ISSUER", issuer)):
        if urlsplit(url).scheme != "https":
            raise ImproperlyConfigured(
                f"Flow OS sign-in for Exo Base: {name} must be an https:// URL."
            )
    parties = tuple(
        p.strip() for p in (authorized_parties or "").split(",") if p.strip()
    )
    parsed_users = parse_users(users)
    if not parsed_users:
        raise ImproperlyConfigured(
            "Flow OS sign-in for Exo Base: EXO_CLERK_USERS lists nobody."
        )
    return ClerkConnectConfig(jwks_url, issuer, parsed_users, parties)
