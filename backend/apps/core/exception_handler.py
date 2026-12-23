from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework.exceptions import APIException, NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler

from apps.core.exceptions import DomainError


def _first_message(detail: Any) -> str:
    if isinstance(detail, dict):
        return _first_message(next(iter(detail.values()))) if detail else ""
    if isinstance(detail, list):
        return _first_message(detail[0]) if detail else ""
    return str(detail)


def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Barcha xatolar bitta shaklda: {code, message, fields}."""
    if isinstance(exc, DomainError):
        fields = {exc.field: [exc.message]} if exc.field else {}
        return Response({"code": exc.code, "message": exc.message, "fields": fields}, status=exc.http_status)
    if isinstance(exc, DjangoValidationError):
        exc = ValidationError(exc.messages)
    elif isinstance(exc, Http404):
        exc = NotFound()

    response = exception_handler(exc, context)
    if response is None:
        return None

    detail = response.data
    if isinstance(exc, ValidationError):
        fields = detail if isinstance(detail, dict) else {}
        response.data = {
            "code": "validation_error",
            "message": _first_message(detail) or "Ma'lumotlar noto'g'ri",
            "fields": fields,
        }
    else:
        code = exc.get_codes() if isinstance(exc, APIException) else "error"
        code = code if isinstance(code, str) else "error"
        message = _first_message(detail.get("detail", detail) if isinstance(detail, dict) else detail)
        response.data = {"code": code, "message": message, "fields": {}}
    return response
