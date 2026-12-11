"""Sign in and out for the screens through Django sessions (Slice 5, D-066).
All data is synthetic."""

from django.contrib.auth import authenticate, login, logout
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework import status as http
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.roles import Role

WRONG_PAIR = "That username and password don't match. Check them and try again."


class SessionUserSerializer(serializers.Serializer):
    username = serializers.CharField()
    roles = serializers.ListField(child=serializers.ChoiceField(choices=Role.choices))


class SessionSerializer(serializers.Serializer):
    user = SessionUserSerializer(allow_null=True, help_text="Null when no one is signed in.")


class SignInSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(style={"input_type": "password"})


class SignInErrorSerializer(serializers.Serializer):
    detail = serializers.CharField()


def _session(user):
    if not user.is_authenticated:
        return {"user": None}
    roles = sorted(user.groups.filter(name__in=Role.values).values_list("name", flat=True))
    return {"user": {"username": user.username, "roles": roles}}


@method_decorator(ensure_csrf_cookie, name="dispatch")
class SessionView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=SessionSerializer)
    def get(self, request):
        return Response(SessionSerializer(_session(request.user)).data)

    @extend_schema(
        request=SignInSerializer, responses={200: SessionSerializer, 400: SignInErrorSerializer}
    )
    def post(self, request):
        # DRF checks CSRF only for signed-in users; check it here too, so another site
        # cannot sign a visitor in to an account of its choosing.
        SessionAuthentication().enforce_csrf(request)
        body = SignInSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        user = authenticate(request, **body.validated_data)
        if user is None:
            return Response({"detail": WRONG_PAIR}, status=http.HTTP_400_BAD_REQUEST)
        login(request, user)
        return Response(SessionSerializer(_session(user)).data)

    @extend_schema(request=None, responses={204: None})
    def delete(self, request):
        SessionAuthentication().enforce_csrf(request)
        logout(request)
        return Response(status=http.HTTP_204_NO_CONTENT)
