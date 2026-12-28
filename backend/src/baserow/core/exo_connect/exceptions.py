class ExoConnectDisabled(Exception):
    """Raised when the Flow OS sign-in is not configured on this instance."""


class ExoConnectInvalidToken(Exception):
    """Raised when the Clerk session token could not be verified."""


class ExoConnectUserNotAllowed(Exception):
    """Raised when the verified Clerk user is not on the EXO_CLERK_USERS list."""


class ExoConnectNoActiveUser(Exception):
    """Raised when the listed Exo Base user does not exist or is deactivated."""
