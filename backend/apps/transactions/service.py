"""Ledger (TransactionService) va to'lov hujjatlari (PaymentService)."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.accounts.capabilities import Capability
from apps.audit.service import AuditService, snapshot
from apps.core.exceptions import InvalidInput, InvalidState
from apps.core.guards import ensure_can, ensure_not_future, ensure_reason, find_replay
from apps.core.money import ZERO, format_uzs, require_positive
from apps.notifications.service import NotificationService
from apps.services.models import OPEN_STATUSES, Service
from apps.services.selectors import lock_service
from apps.settlements.models import RecipientType, SettlementShare, ShareStatus
from apps.transactions.models import (
    Bucket,
    Payment,
    PaymentKind,
    PaymentStatus,
    Transaction,
    TransactionType,
)

if TYPE_CHECKING:
    from apps.accounts.models import User

PAYMENT_AUDIT = ["kind", "status", "amount", "method", "paid_on", "service", "share", "note", "status_reason"]


@dataclass(frozen=True)
class ServiceTotals:
    income: Decimal
    expenses: Decimal
    commission: Decimal


class TransactionService:
    """Ledgerga yozadigan yagona joy."""

    @staticmethod
    def post(
        actor: "User",
        *,
        type: str,
        bucket: str,
        amount: Decimal,
        service: Service,
        occurred_on: date | None = None,
        **links: Any,
    ) -> Transaction:
        return Transaction.objects.create(
            type=type,
            bucket=bucket,
            amount=amount,
            service=service,
            occurred_on=occurred_on or timezone.localdate(),
            created_by=actor,
            **links,
        )

    @staticmethod
    def reverse(actor: "User", entry: Transaction, note: str) -> Transaction:
        return TransactionService.post(
            actor,
            type=TransactionType.ADJUSTMENT,
            bucket=entry.bucket,
            amount=-entry.amount,
            service=entry.service,
            payment=entry.payment,
            expense=entry.expense,
            settlement=entry.settlement,
            reversal_of=entry,
            note=note,
        )

    @staticmethod
    def service_totals(service: Service) -> ServiceTotals:
        rows = (
            Transaction.objects.filter(service=service)
            .order_by()
            .values_list("bucket")
            .annotate(total=Sum("amount"))
        )
        totals = dict(rows)
        return ServiceTotals(
            income=totals.get(Bucket.INCOME, ZERO),
            expenses=totals.get(Bucket.EXPENSE, ZERO),
            commission=totals.get(Bucket.COMMISSION, ZERO),
        )


class PaymentService:
    @classmethod
    def record_income(cls, actor: "User", service: Service, **data: Any) -> Payment:
        return cls._record_client_payment(actor, service, PaymentKind.INCOME, **data)

    @classmethod
    def record_refund(cls, actor: "User", service: Service, **data: Any) -> Payment:
        return cls._record_client_payment(actor, service, PaymentKind.REFUND, **data)

    @staticmethod
    @transaction.atomic
    def _record_client_payment(
        actor: "User",
        service: Service,
        kind: str,
        *,
        idempotency_key: str,
        amount: Decimal,
        method: str,
        paid_on: date,
        note: str = "",
    ) -> Payment:
        ensure_can(actor, Capability.INCOME_RECORD)
        require_positive(amount)
        ensure_not_future(paid_on, "paid_on")
        service = lock_service(service.pk)
        replay = find_replay(
            Payment,
            owner={"created_by": actor},
            key=idempotency_key,
            expected={"kind": kind, "service_id": service.pk, "amount": amount},
        )
        if replay:
            return replay
        PaymentService._require_open(service)
        is_refund = kind == PaymentKind.REFUND
        if is_refund and amount > TransactionService.service_totals(service).income:
            raise InvalidInput("Qaytarish summasi tushgan summadan oshmasligi kerak", field="amount")

        payment = Payment.objects.create(
            kind=kind,
            status=PaymentStatus.PAID,
            service=service,
            amount=amount,
            method=method,
            paid_on=paid_on,
            note=note,
            created_by=actor,
            idempotency_key=idempotency_key,
        )
        TransactionService.post(
            actor,
            type=TransactionType.REFUND if is_refund else TransactionType.INCOME,
            bucket=Bucket.INCOME,
            amount=-amount if is_refund else amount,
            service=service,
            payment=payment,
            occurred_on=paid_on,
            note=note,
        )
        AuditService.record(actor, f"payment.{kind.lower()}", payment, new=snapshot(payment, PAYMENT_AUDIT))
        return payment

    @staticmethod
    @transaction.atomic
    def create_payout(
        actor: "User",
        share: SettlementShare,
        *,
        idempotency_key: str,
        amount: Decimal,
        method: str,
        paid_on: date,
        note: str = "",
        completed: bool = True,
    ) -> Payment:
        """`completed=False` bank o'tkazmasi kabi hali yakunlanmagan to'lov: summa band qilinadi."""
        ensure_can(actor, Capability.PAYOUTS_RECORD)
        require_positive(amount)
        ensure_not_future(paid_on, "paid_on")
        service = lock_service(share.settlement.service_id)
        share = PaymentService._lock_share(share.pk)
        replay = find_replay(
            Payment,
            owner={"created_by": actor},
            key=idempotency_key,
            expected={"kind": PaymentKind.PAYOUT, "share_id": share.pk, "amount": amount},
        )
        if replay:
            return replay
        if amount > share.available:
            raise InvalidInput(f"To'lov qoldiqdan oshmasligi kerak: {format_uzs(share.available)}", field="amount")

        payment = Payment.objects.create(
            kind=PaymentKind.PAYOUT,
            status=PaymentStatus.PENDING,
            service=service,
            share=share,
            amount=amount,
            method=method,
            paid_on=paid_on,
            note=note,
            created_by=actor,
            idempotency_key=idempotency_key,
        )
        share.reserved_amount += amount
        if completed:
            PaymentService._complete_payout(actor, payment, share)
        PaymentService.save_share(share)
        AuditService.record(actor, "payment.payout", payment, new=snapshot(payment, PAYMENT_AUDIT))
        return payment

    @staticmethod
    @transaction.atomic
    def confirm_payout(actor: "User", payment: Payment) -> Payment:
        ensure_can(actor, Capability.PAYOUTS_RECORD)
        payment, share = PaymentService._lock_pending_payout(payment)
        PaymentService._complete_payout(actor, payment, share)
        PaymentService.save_share(share)
        PaymentService._audit_status(actor, payment, PaymentStatus.PENDING)
        return payment

    @staticmethod
    @transaction.atomic
    def fail_payout(actor: "User", payment: Payment, reason: str) -> Payment:
        ensure_can(actor, Capability.PAYOUTS_RECORD)
        payment, share = PaymentService._lock_pending_payout(payment)
        share.reserved_amount -= payment.amount
        PaymentService.save_share(share)
        PaymentService._set_status(payment, PaymentStatus.FAILED, ensure_reason(reason))
        PaymentService._audit_status(actor, payment, PaymentStatus.PENDING)
        return payment

    @staticmethod
    @transaction.atomic
    def cancel(actor: "User", payment: Payment, reason: str) -> Payment:
        """To'lovni bekor qiladi. Ledgerdagi asl yozuv qoladi, unga teskari yozuv qo'shiladi."""
        is_payout = payment.kind == PaymentKind.PAYOUT
        ensure_can(actor, Capability.PAYOUTS_RECORD if is_payout else Capability.INCOME_RECORD)
        reason = ensure_reason(reason)
        service = lock_service(payment.service_id)
        payment = Payment.objects.select_for_update().get(pk=payment.pk)
        if payment.status not in {PaymentStatus.PAID, PaymentStatus.PENDING}:
            raise InvalidState("Bu to'lov allaqachon yopilgan")
        old_status = payment.status

        if is_payout:
            share = PaymentService._lock_share(payment.share_id)
            if old_status == PaymentStatus.PENDING:
                share.reserved_amount -= payment.amount
            else:
                share.paid_amount -= payment.amount
            PaymentService.save_share(share)
        else:
            PaymentService._require_open(service)
            received = TransactionService.service_totals(service).income
            if payment.kind == PaymentKind.INCOME and payment.amount > received:
                raise InvalidState("Bu tushumning bir qismi buyurtmachiga qaytarilgan, avval uni bekor qiling")

        entry = payment.transactions.filter(reversal_of__isnull=True).first()
        if entry:
            TransactionService.reverse(actor, entry, reason)
        PaymentService._set_status(payment, PaymentStatus.CANCELLED, reason)
        PaymentService._audit_status(actor, payment, old_status)
        if is_payout and old_status == PaymentStatus.PAID:
            NotificationService.payout_cancelled(payment)
        return payment

    @staticmethod
    def save_share(share: SettlementShare) -> None:
        if share.amount == ZERO:
            share.status = ShareStatus.CANCELLED
        elif share.paid_amount == ZERO:
            share.status = ShareStatus.PENDING
        elif share.paid_amount < share.amount:
            share.status = ShareStatus.PARTIAL
        else:
            share.status = ShareStatus.PAID
        share.save()

    @staticmethod
    def _complete_payout(actor: "User", payment: Payment, share: SettlementShare) -> None:
        share.reserved_amount -= payment.amount
        share.paid_amount += payment.amount
        is_artist = share.recipient_type == RecipientType.ARTIST
        TransactionService.post(
            actor,
            type=TransactionType.ARTIST_PAYOUT if is_artist else TransactionType.PRODUCER_PAYOUT,
            bucket=Bucket.ARTIST_PAYOUT if is_artist else Bucket.PRODUCER_PAYOUT,
            amount=payment.amount,
            service=payment.service,
            payment=payment,
            settlement=share.settlement,
            occurred_on=payment.paid_on,
            note=payment.note,
        )
        PaymentService._set_status(payment, PaymentStatus.PAID, "")
        NotificationService.payout_paid(payment, share.remaining)

    @staticmethod
    def _lock_pending_payout(payment: Payment) -> tuple[Payment, SettlementShare]:
        lock_service(payment.service_id)
        payment = Payment.objects.select_for_update().get(pk=payment.pk)
        if payment.kind != PaymentKind.PAYOUT or payment.status != PaymentStatus.PENDING:
            raise InvalidState("Faqat jarayondagi to'lov uchun")
        return payment, PaymentService._lock_share(payment.share_id)

    @staticmethod
    def _lock_share(share_id: int) -> SettlementShare:
        return (
            SettlementShare.objects.select_for_update(of=("self",))
            .select_related("settlement", "recipient")
            .get(pk=share_id)
        )

    @staticmethod
    def _require_open(service: Service) -> None:
        if service.status not in OPEN_STATUSES:
            raise InvalidState(f"Xizmat «{service.get_status_display()}» holatida, tushumni o'zgartirib bo'lmaydi")

    @staticmethod
    def _set_status(payment: Payment, status: str, reason: str) -> None:
        payment.status = status
        payment.status_reason = reason
        payment.save(update_fields=["status", "status_reason", "updated_at"])

    @staticmethod
    def _audit_status(actor: "User", payment: Payment, old_status: str) -> None:
        AuditService.record(
            actor,
            f"payment.{payment.status.lower()}",
            payment,
            old={"status": old_status},
            new={"status": payment.status, "reason": payment.status_reason},
        )
