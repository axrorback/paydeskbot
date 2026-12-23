import logging
from datetime import timedelta

from celery import shared_task
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from apps.notifications.models import DeliveryStatus, Notification
from apps.notifications.telegram import DeliveryError, RetryableError, build_keyboard, send_message

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 8
BASE_DELAY = 10
MAX_DELAY = 1800
LEASE = timedelta(minutes=2)
SWEEP_BATCH = 200
PAUSE_KEY = "telegram:paused"


@shared_task(rate_limit="25/s")
def deliver_notification(notification_id: int) -> None:
    if cache.get(PAUSE_KEY):
        return
    notification = _claim(notification_id)
    if notification is None:
        return
    chat_id = notification.user.telegram_id
    if not chat_id or not notification.user.is_active:
        _finish(notification, DeliveryStatus.SKIPPED)
        return
    try:
        send_message(chat_id, notification.text, build_keyboard(notification))
    except RetryableError as exc:
        _retry(notification, exc)
    except DeliveryError as exc:
        _finish(notification, DeliveryStatus.FAILED, str(exc))
    else:
        _finish(notification, DeliveryStatus.SENT)


@shared_task
def sweep_notifications() -> None:
    """Muddati kelgan xabarlarni qayta navbatga qo'yadi (retry va broker uzilishlari uchun)."""
    if cache.get(PAUSE_KEY):
        return
    due = Notification.objects.filter(
        delivery_status=DeliveryStatus.PENDING, next_attempt_at__lte=timezone.now()
    ).order_by("next_attempt_at")
    for pk in due.values_list("pk", flat=True)[:SWEEP_BATCH]:
        deliver_notification.delay(pk)


@transaction.atomic
def _claim(notification_id: int) -> Notification | None:
    """Xabarni qisqa muddatga band qiladi, shunda ikki worker bir xabarni ikki marta yubormaydi."""
    now = timezone.now()
    notification = (
        Notification.objects.select_for_update(skip_locked=True, of=("self",))
        .select_related("user")
        .filter(pk=notification_id, delivery_status=DeliveryStatus.PENDING, next_attempt_at__lte=now)
        .first()
    )
    if notification is None:
        return None
    notification.attempts += 1
    notification.next_attempt_at = now + LEASE
    notification.save(update_fields=["attempts", "next_attempt_at"])
    return notification


def _retry(notification: Notification, error: RetryableError) -> None:
    if error.retry_after:
        cache.set(PAUSE_KEY, 1, error.retry_after)
        notification.attempts -= 1  # Chegara bizning aybimiz emas, urinish hisobga olinmaydi.
    elif notification.attempts >= MAX_ATTEMPTS:
        _finish(notification, DeliveryStatus.FAILED, str(error))
        return
    delay = error.retry_after or min(BASE_DELAY * 2 ** (notification.attempts - 1), MAX_DELAY)
    notification.next_attempt_at = timezone.now() + timedelta(seconds=delay)
    notification.last_error = str(error)[:300]
    notification.save(update_fields=["attempts", "next_attempt_at", "last_error"])


def _finish(notification: Notification, status: str, error: str = "") -> None:
    notification.delivery_status = status
    notification.next_attempt_at = None
    notification.last_error = error[:300]
    notification.sent_at = timezone.now() if status == DeliveryStatus.SENT else None
    notification.save(update_fields=["delivery_status", "next_attempt_at", "last_error", "sent_at"])
    if status == DeliveryStatus.FAILED:
        logger.warning("Xabar yuborilmadi: id=%s sabab=%s", notification.pk, error)
