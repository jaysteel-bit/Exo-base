from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from baserow.api.decorators import map_exceptions, validate_body
from baserow.api.schemas import get_error_schema
from baserow.api.user.serializers import log_in_user
from baserow.core.auth_provider.exceptions import (
    AuthProviderDisabled,
    EmailVerificationRequired,
)
from baserow.core.exo_connect.exceptions import (
    ExoConnectDisabled,
    ExoConnectInvalidToken,
    ExoConnectNoActiveUser,
    ExoConnectUserNotAllowed,
)
from baserow.core.exo_connect.handler import ExoConnectHandler, safe_next
from baserow.core.user.exceptions import DeactivatedUserException

from .errors import (
    ERROR_EXO_CONNECT_DISABLED,
    ERROR_EXO_CONNECT_INVALID_TOKEN,
    ERROR_EXO_CONNECT_NO_ACTIVE_USER,
    ERROR_EXO_CONNECT_SIGN_IN_REFUSED,
    ERROR_EXO_CONNECT_USER_NOT_ALLOWED,
)
from .serializers import ExoConnectSerializer
from .throttling import ExoConnectRateThrottle


class ExoConnectView(APIView):
    # The request is authenticated by the Clerk token in its body, never by a
    # cookie or an existing Baserow session.
    authentication_classes = ()
    permission_classes = (AllowAny,)
    throttle_classes = (ExoConnectRateThrottle,)

    @extend_schema(
        tags=["User"],
        operation_id="exo_connect",
        description=(
            "Flow OS sign-in. Trades a Clerk session token from Flow OS for the "
            "same access token, refresh token and user data the email and "
            "password login returns, plus `redirect`, the safe same-site path to "
            "continue to. Only Clerk users listed in EXO_CLERK_USERS get in. "
            "Answers 404 when the sign-in is not configured."
        ),
        request=ExoConnectSerializer,
        responses={
            200: {"type": "object"},
            400: get_error_schema(["ERROR_REQUEST_BODY_VALIDATION"]),
            401: get_error_schema(["ERROR_EXO_CONNECT_INVALID_TOKEN"]),
            403: get_error_schema(
                [
                    "ERROR_EXO_CONNECT_USER_NOT_ALLOWED",
                    "ERROR_EXO_CONNECT_NO_ACTIVE_USER",
                    "ERROR_EXO_CONNECT_SIGN_IN_REFUSED",
                ]
            ),
            404: get_error_schema(["ERROR_EXO_CONNECT_DISABLED"]),
        },
        auth=[],
    )
    @map_exceptions(
        {
            ExoConnectDisabled: ERROR_EXO_CONNECT_DISABLED,
            ExoConnectInvalidToken: ERROR_EXO_CONNECT_INVALID_TOKEN,
            ExoConnectUserNotAllowed: ERROR_EXO_CONNECT_USER_NOT_ALLOWED,
            ExoConnectNoActiveUser: ERROR_EXO_CONNECT_NO_ACTIVE_USER,
            DeactivatedUserException: ERROR_EXO_CONNECT_NO_ACTIVE_USER,
            AuthenticationFailed: ERROR_EXO_CONNECT_SIGN_IN_REFUSED,
            AuthProviderDisabled: ERROR_EXO_CONNECT_SIGN_IN_REFUSED,
            EmailVerificationRequired: ERROR_EXO_CONNECT_SIGN_IN_REFUSED,
        }
    )
    @validate_body(ExoConnectSerializer)
    def post(self, request, data):
        user = ExoConnectHandler().get_user_for_token(data["token"])
        # The same path the email and password login takes: the active-user and
        # email-verification checks, the tokens, the user data, the session data
        # and the "user signed in" action that updates last_login.
        payload = log_in_user(request, user)
        payload["redirect"] = safe_next(data.get("next"))
        return Response(payload, headers={"Cache-Control": "no-store"})
