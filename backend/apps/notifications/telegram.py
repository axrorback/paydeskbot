"""Telegram Bot API ga xabar yuborish. Xatolar qayta urinib bo'ladigan va bo'lmaydiganga ajratiladi."""

from typing import Any

import httpx
from django.conf import settings

from apps.notifications.models import Notification, NotificationKind


class DeliveryError(Exception):
    """Qayta urinish foydasiz: foydalanuvchi botni bloklagan, chat topilmadi va hokazo."""


class RetryableError(DeliveryError):
    def __init__(self, message: str, retry_after: int | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


def build_keyboard(notification: Notification) -> dict[str, Any] | None:
    rows: list[list[dict[str, Any]]] = []
    if notification.kind == NotificationKind.EXPENSE_REVIEW and notification.expense_id:
        rows.append(
            [
                {"text": "✅ Tasdiqlash", "callback_data": f"exp:ok:{notification.expense_id}"},
                {"text": "❌ Rad etish", "callback_data": f"exp:no:{notification.expense_id}"},
            ]
        )
    if notification.service_id and settings.WEBAPP_URL.startswith("https://"):
        url = f"{settings.WEBAPP_URL}/services/{notification.service_id}"
        rows.append([{"text": "Batafsil", "web_app": {"url": url}}])
    return {"inline_keyboard": rows} if rows else None


def send_message(chat_id: int, text: str, keyboard: dict[str, Any] | None = None) -> None:
    payload: dict[str, Any] = {"chat_id": chat_id, "text": text}
    if keyboard:
        payload["reply_markup"] = keyboard
    url = f"{settings.TELEGRAM_API_BASE}/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
    try:
        response = httpx.post(url, json=payload, timeout=10)
        body = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        # Istisno matnida token bo'lishi mumkin, shuning uchun faqat turi saqlanadi.
        raise RetryableError(f"Telegram bilan aloqa yo'q: {type(exc).__name__}") from None
    if response.is_success and body.get("ok"):
        return
    description = str(body.get("description", response.status_code))[:250]
    if response.status_code == 429:
        raise RetryableError(description, int(body.get("parameters", {}).get("retry_after", 5)))
    if response.status_code >= 500:
        raise RetryableError(description)
    raise DeliveryError(description)
