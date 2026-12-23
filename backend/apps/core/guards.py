"""Service layer uchun umumiy tekshiruvlar. API ham, bot ham shu yerdan o'tadi."""

from datetime import date
from typing import TYPE_CHECKING, Any

from django.db.models import Model
from django.utils import timezone

from apps.core.exceptions import AccessDenied, Conflict, InvalidInput

if TYPE_CHECKING:
    from apps.accounts.models import User


def ensure_can(actor: "User", capability: str) -> None:
    if not actor.has_capability(capability):
        raise AccessDenied("Bu amal uchun ruxsatingiz yo'q")


def ensure_not_future(value: date, field: str) -> date:
    if value > timezone.localdate():
        raise InvalidInput("Sana kelajakda bo'lishi mumkin emas", field=field)
    return value


def ensure_reason(value: str) -> str:
    value = value.strip()
    if len(value) < 3:
        raise InvalidInput("Sababni yozing", field="reason")
    return value[:300]


def find_replay[ModelT: Model](
    model: type[ModelT], *, owner: dict[str, "User"], key: str, expected: dict[str, Any]
) -> ModelT | None:
    """Idempotency: shu kalit bilan oldin yaratilgan yozuvni qaytaradi.

    Kalit bir xil, mazmun esa boshqa bo'lsa, bu yangi amal emas, xato hisoblanadi.
    """
    existing = model._default_manager.filter(**owner, idempotency_key=key).first()
    if existing is None:
        return None
    if any(getattr(existing, name) != value for name, value in expected.items()):
        raise Conflict("Bu Idempotency-Key boshqa ma'lumot bilan ishlatilgan")
    return existing
