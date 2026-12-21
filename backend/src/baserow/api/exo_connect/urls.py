from django.urls import re_path

from .views import ExoConnectView

app_name = "baserow.api.exo_connect"

urlpatterns = [
    re_path(r"^$", ExoConnectView.as_view(), name="connect"),
]
