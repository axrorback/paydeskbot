import uuid
from collections.abc import Callable

from django.http import HttpRequest, HttpResponse

from apps.core.context import RequestContext, reset_context, set_context
from apps.core.net import client_ip


class RequestContextMiddleware:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        request_id = uuid.uuid4().hex[:16]
        token = set_context(RequestContext(request_id=request_id, ip_address=client_ip(request), channel="web"))
        try:
            response = self.get_response(request)
        finally:
            reset_context(token)
        response["X-Request-ID"] = request_id
        return response
