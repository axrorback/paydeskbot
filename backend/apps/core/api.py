from rest_framework.request import Request

from apps.core.exceptions import InvalidInput


def idempotency_key(request: Request) -> str:
    """Pul va yozuv yaratadigan so'rovlarda majburiy sarlavha."""
    key = request.headers.get("Idempotency-Key", "").strip()
    if not 8 <= len(key) <= 64:
        raise InvalidInput("Idempotency-Key sarlavhasi 8-64 belgi bo'lishi kerak")
    return key
