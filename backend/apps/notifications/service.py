"""Kimga nima yuborilishini hal qiladi va xabarni outbox jadvaliga yozadi.

Xabar biznes amali bilan bitta tranzaksiyada saqlanadi: amal bekor bo'lsa xabar ham ketmaydi,
broker ishlamay qolsa uni `sweep_notifications` keyinroq yuboradi.
"""

import logging
from collections.abc import Iterable
from decimal import Decimal
from typing import TYPE_CHECKING

from django.db import transaction
from django.utils import timezone

from apps.accounts.capabilities import Capability, Role
from apps.accounts.models import User
from apps.notifications import texts
from apps.notifications.models import DeliveryStatus, Notification, NotificationKind
from apps.settlements.models import ShareStatus

if TYPE_CHECKING:
    from apps.expenses.models import Expense
    from apps.services.models import Service
    from apps.settlements.models import SettlementShare
    from apps.transactions.models import Payment

logger = logging.getLogger(__name__)


def _enqueue(notification_ids: list[int]) -> None:
    from apps.notifications.tasks import deliver_notification

    try:
        for notification_id in notification_ids:
            deliver_notification.delay(notification_id)
    except Exception:
        logger.warning("Broker javob bermadi, xabarlar navbatda qoldi", exc_info=True)


class NotificationService:
    @staticmethod
    def notify(
        users: Iterable[User],
        kind: str,
        text: str,
        *,
        service: "Service | None" = None,
        expense: "Expense | None" = None,
    ) -> list[Notification]:
        now = timezone.now()
        rows = []
        for user in {user.pk: user for user in users if user.is_active}.values():
            deliverable = bool(user.telegram_id and user.telegram_notifications)
            rows.append(
                Notification(
                    user=user,
                    kind=kind,
                    text=text[:1000],
                    service=service,
                    expense=expense,
                    delivery_status=DeliveryStatus.PENDING if deliverable else DeliveryStatus.SKIPPED,
                    next_attempt_at=now if deliverable else None,
                )
            )
        created = Notification.objects.bulk_create(rows)
        pending = [row.pk for row in created if row.delivery_status == DeliveryStatus.PENDING]
        if pending:
            transaction.on_commit(lambda: _enqueue(pending))
        return created

    @classmethod
    def service_confirmed(cls, service: "Service", actor: User) -> None:
        text = texts.service_confirmed(service.title, service.event_date, service.agreed_amount)
        admins = User.objects.filter(role=Role.ADMIN, is_active=True).exclude(pk=actor.pk)
        cls.notify([*cls._parties(service), *admins], NotificationKind.SERVICE, text, service=service)

    @classmethod
    def service_cancelled(cls, service: "Service", actor: User) -> None:
        text = texts.service_cancelled(service.title, service.cancel_reason)
        cls.notify(cls._parties(service), NotificationKind.SERVICE, text, service=service)

    @classmethod
    def expense_submitted(cls, expense: "Expense") -> None:
        reviewers = [
            user
            for user in User.objects.filter(role=Role.ADMIN, is_active=True).exclude(pk=expense.submitted_by_id)
            if user.has_capability(Capability.EXPENSES_APPROVE)
        ]
        text = texts.expense_submitted(
            expense.get_category_display(),
            expense.amount,
            expense.service.title,
            expense.submitted_by.full_name,
        )
        cls.notify(reviewers, NotificationKind.EXPENSE_REVIEW, text, service=expense.service, expense=expense)

    @classmethod
    def expense_reviewed(cls, expense: "Expense", actor: User) -> None:
        if expense.submitted_by_id == actor.pk:
            return
        text = texts.expense_reviewed(
            expense.get_category_display(),
            expense.amount,
            expense.get_status_display(),
            expense.decision_reason,
        )
        cls.notify(
            [expense.submitted_by], NotificationKind.EXPENSE, text, service=expense.service, expense=expense
        )

    @classmethod
    def settlement_approved(cls, service: "Service", shares: list["SettlementShare"]) -> None:
        """Har kim faqat o'z ulushini ko'radi."""
        for share in shares:
            text = texts.settlement_approved(service.title, share.amount)
            cls.notify([share.recipient], NotificationKind.SETTLEMENT, text, service=service)

    @classmethod
    def settlement_adjusted(cls, service: "Service", shares: list["SettlementShare"], reason: str) -> None:
        for share in shares:
            text = texts.settlement_adjusted(service.title, share.amount, reason)
            cls.notify([share.recipient], NotificationKind.SETTLEMENT, text, service=service)

    @classmethod
    def settlement_reversed(cls, service: "Service", shares: list["SettlementShare"], reason: str) -> None:
        recipients = [share.recipient for share in shares if share.status == ShareStatus.CANCELLED]
        text = texts.settlement_reversed(service.title, reason)
        cls.notify(recipients, NotificationKind.SETTLEMENT, text, service=service)

    @classmethod
    def payout_paid(cls, payment: "Payment", remaining: Decimal) -> None:
        text = texts.payout_paid(payment.amount, payment.service.title, remaining)
        cls.notify([payment.share.recipient], NotificationKind.PAYMENT, text, service=payment.service)

    @classmethod
    def payout_cancelled(cls, payment: "Payment") -> None:
        text = texts.payout_cancelled(payment.amount, payment.service.title, payment.status_reason)
        cls.notify([payment.share.recipient], NotificationKind.PAYMENT, text, service=payment.service)

    @staticmethod
    def _parties(service: "Service") -> list[User]:
        parties = [service.artist.user]
        if service.producer:
            parties.append(service.producer.user)
        return parties
