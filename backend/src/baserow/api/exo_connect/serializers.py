from rest_framework import serializers


class ExoConnectSerializer(serializers.Serializer):
    token = serializers.CharField(
        max_length=16384,
        trim_whitespace=True,
        help_text="The Clerk session token Flow OS signed in with.",
    )
    next = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=2048,
        help_text="A same-site path to continue to. Anything else is ignored.",
    )
