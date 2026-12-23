from typing import TYPE_CHECKING

from rest_framework.permissions import BasePermission
from rest_framework.request import Request

from apps.accounts.capabilities import Capability

if TYPE_CHECKING:
    from rest_framework.views import APIView


class IsFullyAuthenticated(BasePermission):
    """Sessiya bor va (administrator uchun) ikkinchi bosqich ham o'tilgan."""

    message = "Kirish uchun tasdiqlash talab qilinadi"

    def has_permission(self, request: Request, view: "APIView") -> bool:
        user = request.user
        return bool(user and user.is_authenticated and request.auth and request.auth.is_verified)


class IsAdmin(IsFullyAuthenticated):
    message = "Bu amal faqat administrator uchun"

    def has_permission(self, request: Request, view: "APIView") -> bool:
        return super().has_permission(request, view) and request.user.is_admin


def requires(*capabilities: Capability) -> type[BasePermission]:
    """Barcha ko'rsatilgan ruxsatlarni talab qiladigan permission klassi."""

    class HasCapabilities(IsFullyAuthenticated):
        message = "Bu amal uchun ruxsatingiz yo'q"

        def has_permission(self, request: Request, view: "APIView") -> bool:
            return super().has_permission(request, view) and all(
                request.user.has_capability(capability) for capability in capabilities
            )

    return HasCapabilities
