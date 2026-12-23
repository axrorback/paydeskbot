from django_filters import rest_framework as filters
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.capabilities import Capability, Role
from apps.accounts.models import User
from apps.accounts.serializers import (
    CodeSerializer,
    MeSerializer,
    TelegramLoginSerializer,
    UserSerializer,
    UserWriteSerializer,
    WebLoginSerializer,
)
from apps.accounts.service import AuthService, IssuedSession, TwoFactorService, UserService
from apps.core.permissions import requires


def _session_payload(issued: IssuedSession) -> dict[str, object]:
    return {
        "token": issued.token,
        "expires_at": issued.session.expires_at,
        "second_factor": issued.second_factor,
    }


class TelegramLoginView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request: Request) -> Response:
        data = TelegramLoginSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(_session_payload(AuthService.login_with_telegram(data.validated_data["init_data"])))


class WebLoginView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request: Request) -> Response:
        data = WebLoginSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(_session_payload(AuthService.login_with_web_token(data.validated_data["token"])))


class SessionView(APIView):
    """Sessiya holati. Ikkinchi bosqich o'tilmagan bo'lsa ham ishlaydi."""

    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        return Response({"second_factor": AuthService.second_factor(request.auth)})

    def delete(self, request: Request) -> Response:
        AuthService.logout(request.auth)
        return Response(status=status.HTTP_204_NO_CONTENT)


class TwoFactorSetupView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "auth"

    def post(self, request: Request) -> Response:
        return Response(TwoFactorService.begin_setup(request.auth))


class TwoFactorVerifyView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "auth"

    def post(self, request: Request) -> Response:
        data = CodeSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        TwoFactorService.verify(request.auth, data.validated_data["code"])
        return Response({"second_factor": "none"})


class MeView(APIView):
    def get(self, request: Request) -> Response:
        return Response(MeSerializer(request.user).data)

    def patch(self, request: Request) -> Response:
        serializer = MeSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class UserFilter(filters.FilterSet):
    search = filters.CharFilter(field_name="full_name", lookup_expr="icontains")

    class Meta:
        model = User
        fields = ["role", "is_active"]


class UserViewSet(viewsets.ReadOnlyModelViewSet):
    """San'atkor va produserlar o'z modulida yaratiladi, bu yerda faqat administrator qo'shiladi."""

    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [requires(Capability.USERS_MANAGE)]
    filterset_class = UserFilter

    def create(self, request: Request) -> Response:
        data = UserWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        user = UserService.create_admin(request.user, **data.validated_data)
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request: Request, pk: str | None = None) -> Response:
        user = self.get_object()
        data = UserWriteSerializer(user, data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        return Response(UserSerializer(UserService.update(request.user, user, **data.validated_data)).data)

    @action(detail=True, methods=["post"])
    def invite(self, request: Request, pk: str | None = None) -> Response:
        return Response({"url": UserService.create_invite(request.user, self.get_object())})


class CapabilityListView(APIView):
    permission_classes = [requires(Capability.USERS_MANAGE)]

    def get(self, request: Request) -> Response:
        from apps.accounts.capabilities import ROLE_CAPABILITIES

        return Response(
            {
                role: [{"value": c.value, "label": c.label} for c in Capability if c in ROLE_CAPABILITIES[role]]
                for role in Role.values
            }
        )
