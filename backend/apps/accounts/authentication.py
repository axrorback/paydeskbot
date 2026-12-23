from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.request import Request

from apps.accounts.models import AuthSession, User
from apps.accounts.service import AuthService


class SessionTokenAuthentication(BaseAuthentication):
    """`Authorization: Bearer <token>`. Cookie ishlatilmaydi, shuning uchun CSRF yuzasi yo'q."""

    def authenticate(self, request: Request) -> tuple[User, AuthSession] | None:
        parts = get_authorization_header(request).split()
        if not parts or parts[0].lower() != b"bearer":
            return None
        if len(parts) != 2:
            raise AuthenticationFailed("Token noto'g'ri")
        session = AuthService.resolve(parts[1].decode("latin-1"))
        if session is None:
            raise AuthenticationFailed("Sessiya tugagan, qaytadan kiring")
        return session.user, session

    def authenticate_header(self, request: Request) -> str:
        return "Bearer"


class SessionTokenScheme(OpenApiAuthenticationExtension):
    target_class = SessionTokenAuthentication
    name = "sessionToken"

    def get_security_definition(self, auto_schema) -> dict[str, str]:
        return {"type": "http", "scheme": "bearer"}
