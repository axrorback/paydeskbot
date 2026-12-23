"""Telegram Web App initData imzosini tekshirish.

https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app
"""

import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from urllib.parse import parse_qsl

from django.conf import settings

from apps.core.exceptions import AccessDenied

_CLOCK_SKEW = 60


@dataclass(frozen=True)
class TelegramIdentity:
    telegram_id: int
    username: str


def verify_init_data(init_data: str, *, now: float | None = None) -> TelegramIdentity:
    denied = AccessDenied("Telegram ma'lumotlari tasdiqlanmadi. Ilovani botdan qayta oching")
    if not settings.TELEGRAM_BOT_TOKEN:
        raise denied
    try:
        pairs = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True, max_num_fields=32)
    except ValueError as exc:
        raise denied from exc
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise denied

    received = fields.pop("hash", "")
    check_string = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", settings.TELEGRAM_BOT_TOKEN.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected.encode(), received.encode()):
        raise denied

    current = time.time() if now is None else now
    try:
        age = current - int(fields["auth_date"])
        user = json.loads(fields["user"])
        identity = TelegramIdentity(int(user["id"]), str(user.get("username") or "")[:64])
    except (KeyError, ValueError, TypeError) as exc:
        raise denied from exc
    if not -_CLOCK_SKEW <= age <= settings.TELEGRAM_INIT_DATA_MAX_AGE:
        raise AccessDenied("Sessiya muddati tugagan. Ilovani botdan qayta oching")
    return identity
