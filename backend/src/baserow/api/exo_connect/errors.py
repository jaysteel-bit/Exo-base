from rest_framework.status import (
    HTTP_401_UNAUTHORIZED,
    HTTP_403_FORBIDDEN,
    HTTP_404_NOT_FOUND,
)

ERROR_EXO_CONNECT_DISABLED = (
    "ERROR_EXO_CONNECT_DISABLED",
    HTTP_404_NOT_FOUND,
    "Flow OS sign-in is not set up on this Exo Base instance.",
)
ERROR_EXO_CONNECT_INVALID_TOKEN = (
    "ERROR_EXO_CONNECT_INVALID_TOKEN",
    HTTP_401_UNAUTHORIZED,
    "Your Flow OS session could not be verified. Reopen Exo Base from Flow OS.",
)
ERROR_EXO_CONNECT_USER_NOT_ALLOWED = (
    "ERROR_EXO_CONNECT_USER_NOT_ALLOWED",
    HTTP_403_FORBIDDEN,
    "This Flow OS account is not allowed into Exo Base.",
)
ERROR_EXO_CONNECT_NO_ACTIVE_USER = (
    "ERROR_EXO_CONNECT_NO_ACTIVE_USER",
    HTTP_403_FORBIDDEN,
    "This Flow OS account has no active Exo Base user.",
)
ERROR_EXO_CONNECT_SIGN_IN_REFUSED = (
    "ERROR_EXO_CONNECT_SIGN_IN_REFUSED",
    HTTP_403_FORBIDDEN,
    "Exo Base refused to sign this user in. Use the Exo Base password instead.",
)
