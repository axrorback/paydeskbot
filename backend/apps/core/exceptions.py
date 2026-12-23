"""Domen xatolari. Service layer HTTP haqida bilmaydi, shu sababli o'z istisnolarini ko'taradi."""


class DomainError(Exception):
    """Foydalanuvchiga ko'rsatsa bo'ladigan biznes qoidasi xatosi."""

    code = "domain_error"
    http_status = 422

    def __init__(self, message: str, *, field: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.field = field


class InvalidInput(DomainError):
    code = "invalid_input"
    http_status = 400


class InvalidState(DomainError):
    code = "invalid_state"
    http_status = 409


class Conflict(DomainError):
    code = "conflict"
    http_status = 409


class AccessDenied(DomainError):
    code = "permission_denied"
    http_status = 403
