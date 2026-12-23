import ipaddress

from django.conf import settings
from django.http import HttpRequest


def client_ip(request: HttpRequest) -> str | None:
    """X-Forwarded-For ga faqat o'zimizning proksilar qo'shgan qismida ishonamiz."""
    candidate = request.META.get("REMOTE_ADDR", "")
    if settings.TRUSTED_PROXY_COUNT:
        chain = [p.strip() for p in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",") if p.strip()]
        if chain:
            candidate = chain[-min(settings.TRUSTED_PROXY_COUNT, len(chain))]
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None
