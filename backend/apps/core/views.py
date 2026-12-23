import logging

from django.core.cache import cache
from django.db import connection
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)


class LivenessView(APIView):
    """Jarayon tirikmi. Tashqi xizmatlarga bog'liq emas."""

    authentication_classes: list = []
    permission_classes = [AllowAny]
    throttle_classes: list = []
    schema = None

    def get(self, request: Request) -> Response:
        return Response({"status": "ok"})


class ReadinessView(APIView):
    """Baza va Redis bilan aloqa bormi."""

    authentication_classes: list = []
    permission_classes = [AllowAny]
    throttle_classes: list = []
    schema = None

    def get(self, request: Request) -> Response:
        checks = {"database": self._database(), "cache": self._cache()}
        healthy = all(checks.values())
        return Response({"status": "ok" if healthy else "error", "checks": checks}, status=200 if healthy else 503)

    @staticmethod
    def _database() -> bool:
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            return True
        except Exception:
            logger.exception("Baza tayyor emas")
            return False

    @staticmethod
    def _cache() -> bool:
        try:
            cache.set("health", "1", 5)
            return cache.get("health") == "1"
        except Exception:
            logger.exception("Redis tayyor emas")
            return False
