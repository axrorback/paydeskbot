from collections.abc import Iterable, Mapping
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from django.db.models import Model

from apps.audit.models import AuditLog
from apps.core.context import get_context

if TYPE_CHECKING:
    from apps.accounts.models import User


def _plain(value: Any) -> Any:
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, Model):
        return value.pk
    if isinstance(value, list | tuple | set | frozenset):
        return [_plain(item) for item in value]
    if value is None or isinstance(value, str | int | bool):
        return value
    return str(value)


def snapshot(obj: Model, fields: Iterable[str]) -> dict[str, Any]:
    return {field: _plain(getattr(obj, field)) for field in fields}


class AuditService:
    @staticmethod
    def record(
        user: "User | None",
        action: str,
        obj: Model,
        *,
        old: Mapping[str, Any] | None = None,
        new: Mapping[str, Any] | None = None,
    ) -> AuditLog:
        """Yangilanishda faqat haqiqatan o'zgargan maydonlar yoziladi."""
        old, new = dict(old or {}), dict(new or {})
        if old and new:
            changed = {key for key in old.keys() | new.keys() if old.get(key) != new.get(key)}
            old = {key: value for key, value in old.items() if key in changed}
            new = {key: value for key, value in new.items() if key in changed}
        context = get_context()
        return AuditLog.objects.create(
            user=user,
            action=action,
            object_type=obj._meta.model_name,
            object_id=str(obj.pk),
            old_values={key: _plain(value) for key, value in old.items()},
            new_values={key: _plain(value) for key, value in new.items()},
            ip_address=context.ip_address,
            channel=context.channel,
            request_id=context.request_id,
        )
