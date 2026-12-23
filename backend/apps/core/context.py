"""Joriy so'rov haqidagi ma'lumot (IP, request id). Audit va loglar shu yerdan oladi."""

from contextvars import ContextVar
from dataclasses import dataclass


@dataclass(frozen=True)
class RequestContext:
    request_id: str = "-"
    ip_address: str | None = None
    channel: str = "system"


_current: ContextVar[RequestContext] = ContextVar("request_context", default=RequestContext())  # noqa: B039 (muzlatilgan dataclass)


def get_context() -> RequestContext:
    return _current.get()


def set_context(context: RequestContext):
    return _current.set(context)


def reset_context(token) -> None:
    _current.reset(token)
