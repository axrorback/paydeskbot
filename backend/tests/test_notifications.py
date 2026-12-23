from decimal import Decimal

import httpx
import pytest
from django.core.cache import cache
from django.utils import timezone

from apps.expenses.service import ExpenseService
from apps.notifications import tasks, telegram
from apps.notifications.models import Notification
from apps.transactions.service import PaymentService

pytestmark = pytest.mark.django_db


def texts(user) -> list[str]:
    return list(Notification.objects.filter(user=user).order_by("id").values_list("text", flat=True))


def test_parties_get_their_own_messages(artist, producer, settled, pay):
    pay(settled.shares.get(recipient_type="ARTIST"), "2000000")
    mine = "\n".join(texts(artist.user))
    assert "Sana: 25-dekabr. Summa: 10 000 000 UZS." in mine
    assert "ulushingiz: 4 320 000 UZS" in mine
    assert "Hisobingizga 2 000 000 UZS to'lov qayd etildi" in mine
    assert "Qoldiq: 2 320 000 UZS" in mine
    assert "2 880 000" not in mine
    assert "4 320 000" not in "\n".join(texts(producer.user))


def test_expense_messages_follow_roles(admin, artist, producer, service, add_expense):
    before = len(texts(artist.user))
    expense = add_expense(service, "500000", actor=producer.user, approve=False)
    review = Notification.objects.get(user=admin, kind="EXPENSE_REVIEW")
    assert "Transport — 500 000 UZS. Tasdiqlanishi kutilmoqda." in review.text
    assert telegram.build_keyboard(review)["inline_keyboard"][0][0]["callback_data"] == f"exp:ok:{expense.pk}"
    ExpenseService.reject(admin, expense, "Chek yo'q")
    assert "Chek yo'q" in texts(producer.user)[-1]
    assert len(texts(artist.user)) == before


def test_message_is_not_kept_when_operation_fails(settled, pay, artist):
    before = Notification.objects.count()
    with pytest.raises(Exception, match="qoldiqdan oshmasligi"):
        pay(settled.shares.get(recipient_type="ARTIST"), "99999999")
    assert Notification.objects.count() == before


def test_opted_out_users_get_only_in_app_messages(artist, make_service):
    artist.user.telegram_notifications = False
    artist.user.save()
    make_service()
    assert Notification.objects.get(user=artist.user).delivery_status == "SKIPPED"


@pytest.fixture
def notification(artist, service) -> Notification:
    return Notification.objects.get(user=artist.user)


@pytest.fixture
def telegram_replies(monkeypatch):
    def install(*responses):
        queue, sent = list(responses), []

        def fake_post(url, json, timeout):
            sent.append(json)
            reply = queue.pop(0)
            if isinstance(reply, Exception):
                raise reply
            status, body = reply
            return httpx.Response(status, json=body)

        monkeypatch.setattr(telegram.httpx, "post", fake_post)
        return sent

    return install


def deliver(notification: Notification) -> Notification:
    Notification.objects.filter(pk=notification.pk, delivery_status="PENDING").update(
        next_attempt_at=timezone.now()
    )
    tasks.deliver_notification(notification.pk)
    notification.refresh_from_db()
    return notification


def test_delivery_success_happens_once(notification, telegram_replies):
    sent = telegram_replies((200, {"ok": True}))
    assert deliver(notification).delivery_status == "SENT"
    deliver(notification)
    assert len(sent) == 1
    assert sent[0]["chat_id"] == notification.user.telegram_id


def test_rate_limit_pauses_all_sending(notification, telegram_replies):
    telegram_replies((429, {"ok": False, "description": "Too Many Requests", "parameters": {"retry_after": 17}}))
    deliver(notification)
    assert (notification.delivery_status, notification.attempts) == ("PENDING", 0)
    assert 10 < (notification.next_attempt_at - timezone.now()).total_seconds() <= 17
    assert cache.get(tasks.PAUSE_KEY)


def test_temporary_errors_are_retried_then_given_up(notification, telegram_replies):
    telegram_replies(httpx.ConnectError("bot123456:TEST-TOKEN"), *[(502, {"ok": False})] * 7)
    deliver(notification)
    assert notification.delivery_status == "PENDING"
    assert "TEST-TOKEN" not in notification.last_error
    for _ in range(7):
        deliver(notification)
    assert (notification.delivery_status, notification.attempts) == ("FAILED", 8)


def test_blocked_bot_is_not_retried(notification, telegram_replies):
    telegram_replies((403, {"ok": False, "description": "Forbidden: bot was blocked by the user"}))
    assert deliver(notification).delivery_status == "FAILED"


def test_sweep_requeues_due_messages(notification, monkeypatch):
    queued = []
    monkeypatch.setattr(tasks.deliver_notification, "delay", queued.append)
    tasks.sweep_notifications()
    assert notification.pk in queued


def test_cancelled_payout_is_announced(admin, artist, settled, pay):
    payment = pay(settled.shares.get(recipient_type="ARTIST"), "1000")
    PaymentService.cancel(admin, payment, "Xato to'lov")
    assert "bekor qilindi" in texts(artist.user)[-1]


def test_users_read_only_their_notifications(admin, artist, producer, service, client_for):
    client = client_for(artist.user)
    assert client.get("/api/v1/notifications/unread/").data == {"unread": 1}
    foreign = Notification.objects.get(user=producer.user)
    client.post("/api/v1/notifications/read/", {"ids": [foreign.pk]}, format="json")
    foreign.refresh_from_db()
    assert foreign.read_at is None
    client.post("/api/v1/notifications/read/", {}, format="json")
    assert client.get("/api/v1/notifications/unread/").data == {"unread": 0}


def test_amount_decimal_format():
    from apps.core.money import format_uzs

    assert format_uzs(Decimal("10000000.00")) == "10 000 000 UZS"
