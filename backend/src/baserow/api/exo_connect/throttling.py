from rest_framework.throttling import SimpleRateThrottle

from baserow.core.utils import get_user_remote_ip_address_from_request


class ExoConnectRateThrottle(SimpleRateThrottle):
    """
    Limits Flow OS sign-in attempts per IP address. Legitimate use is one request
    each time the Exo Base pane opens.
    """

    scope = "exo_connect"
    rate = "30/m"

    def get_cache_key(self, request, view):
        return self.cache_format % {
            "scope": self.scope,
            "ident": get_user_remote_ip_address_from_request(request),
        }
