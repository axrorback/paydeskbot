"""Hisob-kitob: ko'rib chiqish, tasdiqlash, tuzatish va bekor qilish."""

import hashlib
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING

from django.db import transaction
from django.utils import timezone

from apps.accounts.capabilities import Capability
from apps.audit.service import AuditService, snapshot
from apps.core.exceptions import Conflict, InvalidInput, InvalidState
from apps.core.guards import ensure_can, ensure_reason, find_replay
from apps.core.money import ZERO, format_uzs, require_whole
from apps.expenses.models import ExpenseStatus
from apps.finance.calculator import SettlementResult, SplitTerms, calculate_settlement
from apps.notifications.service import NotificationService
from apps.services.models import Service, ServiceStatus
from apps.services.selectors import lock_service
from apps.settlements.models import (
    RecipientType,
    Settlement,
    SettlementAdjustment,
    SettlementShare,
    SettlementStatus,
    ShareStatus,
)
from apps.transactions.models import Bucket, TransactionType
from apps.transactions.service import PaymentService, TransactionService

if TYPE_CHECKING:
    from apps.accounts.models import User

_RESULT_FIELDS = [
    "gross_income",
    "approved_expenses",
    "net_profit",
    "admin_commission",
    "distributable_profit",
    "artist_share",
    "producer_share",
]
_AUDIT_FIELDS = [
    "service",
    "revision",
    "status",
    "admin_percentage",
    "artist_percentage",
    "producer_percentage",
    *_RESULT_FIELDS,
]


@dataclass(frozen=True)
class SettlementPreview:
    result: SettlementResult
    terms: SplitTerms
    pending_expenses: int
    unpaid_by_client: Decimal
    fingerprint: str


class SettlementService:
    @staticmethod
    def preview(service: Service) -> SettlementPreview:
        terms = SplitTerms(service.admin_percentage, service.artist_percentage, service.producer_percentage)
        totals = TransactionService.service_totals(service)
        result = calculate_settlement(totals.income, totals.expenses, terms)
        parts = [service.pk, service.artist_id, service.producer_id, terms, result]
        return SettlementPreview(
            result=result,
            terms=terms,
            pending_expenses=service.expenses.filter(status=ExpenseStatus.PENDING).count(),
            unpaid_by_client=max(service.agreed_amount - totals.income, ZERO),
            fingerprint=hashlib.sha256(repr(parts).encode()).hexdigest(),
        )

    @staticmethod
    @transaction.atomic
    def approve(actor: "User", service: Service, fingerprint: str) -> Settlement:
        """`fingerprint` administrator aynan qaysi raqamlarni ko'rib tasdiqlaganini bildiradi."""
        ensure_can(actor, Capability.SETTLEMENTS_APPROVE)
        service = lock_service(service.pk)
        if service.status != ServiceStatus.SETTLEMENT_PENDING:
            raise InvalidState("Xizmat hisob-kitobga yuborilmagan yoki allaqachon tasdiqlangan")
        preview = SettlementService.preview(service)
        if preview.pending_expenses:
            raise InvalidState(f"Avval {preview.pending_expenses} ta kutilayotgan xarajatni ko'rib chiqing")
        if preview.fingerprint != fingerprint:
            raise Conflict("Raqamlar o'zgargan. Hisobni qayta ko'rib chiqing")

        result, terms = preview.result, preview.terms
        settlement = Settlement.objects.create(
            service=service,
            revision=service.settlements.count() + 1,
            admin_percentage=terms.admin_percentage,
            artist_percentage=terms.artist_percentage,
            producer_percentage=terms.producer_percentage,
            approved_by=actor,
            **{name: getattr(result, name) for name in _RESULT_FIELDS},
        )
        if result.admin_commission:
            TransactionService.post(
                actor,
                type=TransactionType.ADMIN_COMMISSION,
                bucket=Bucket.COMMISSION,
                amount=result.admin_commission,
                service=service,
                settlement=settlement,
            )
        shares = SettlementService._apply_shares(settlement, result)
        service.status = ServiceStatus.SETTLED
        service.save(update_fields=["status", "updated_at"])
        AuditService.record(actor, "settlement.approved", settlement, new=snapshot(settlement, _AUDIT_FIELDS))
        NotificationService.settlement_approved(service, shares)
        return settlement

    @staticmethod
    @transaction.atomic
    def adjust(
        actor: "User",
        settlement: Settlement,
        *,
        idempotency_key: str,
        gross_delta: Decimal,
        expense_delta: Decimal,
        reason: str,
    ) -> SettlementAdjustment:
        """Tushum yoki xarajat farqini kiritadi, ulushlar o'sha kelishuv foizi bilan qayta hisoblanadi."""
        ensure_can(actor, Capability.SETTLEMENTS_APPROVE)
        reason = ensure_reason(reason)
        require_whole(gross_delta, "gross_delta")
        require_whole(expense_delta, "expense_delta")
        if gross_delta == ZERO and expense_delta == ZERO:
            raise InvalidInput("Tushum yoki xarajat farqini kiriting", field="gross_delta")

        service = lock_service(settlement.service_id)
        settlement = Settlement.objects.select_for_update().get(pk=settlement.pk)
        replay = find_replay(
            SettlementAdjustment,
            owner={"created_by": actor},
            key=idempotency_key,
            expected={
                "settlement_id": settlement.pk,
                "gross_delta": gross_delta,
                "expense_delta": expense_delta,
            },
        )
        if replay:
            return replay
        SettlementService._require_active(settlement)

        totals = TransactionService.service_totals(service)
        gross, expenses = totals.income + gross_delta, totals.expenses + expense_delta
        if gross < ZERO:
            raise InvalidInput("Tushum manfiy bo'lib qoladi", field="gross_delta")
        if expenses < ZERO:
            raise InvalidInput("Xarajat manfiy bo'lib qoladi", field="expense_delta")
        terms = SplitTerms(
            settlement.admin_percentage, settlement.artist_percentage, settlement.producer_percentage
        )
        result = calculate_settlement(gross, expenses, terms)
        before = SettlementService._share_amounts(settlement)
        shares = SettlementService._apply_shares(settlement, result)

        adjustment = SettlementAdjustment.objects.create(
            settlement=settlement,
            gross_delta=gross_delta,
            expense_delta=expense_delta,
            commission_delta=result.admin_commission - totals.commission,
            artist_delta=result.artist_share - before.get(RecipientType.ARTIST, ZERO),
            producer_delta=result.producer_share - before.get(RecipientType.PRODUCER, ZERO),
            reason=reason,
            created_by=actor,
            idempotency_key=idempotency_key,
        )
        for bucket, amount in (
            (Bucket.INCOME, gross_delta),
            (Bucket.EXPENSE, expense_delta),
            (Bucket.COMMISSION, adjustment.commission_delta),
        ):
            if amount:
                TransactionService.post(
                    actor,
                    type=TransactionType.ADJUSTMENT,
                    bucket=bucket,
                    amount=amount,
                    service=service,
                    settlement=settlement,
                    adjustment=adjustment,
                    note=reason,
                )
        AuditService.record(
            actor,
            "settlement.adjusted",
            settlement,
            new=snapshot(
                adjustment,
                ["gross_delta", "expense_delta", "commission_delta", "artist_delta", "producer_delta", "reason"],
            ),
        )
        NotificationService.settlement_adjusted(service, shares, reason)
        return adjustment

    @staticmethod
    @transaction.atomic
    def reverse(actor: "User", settlement: Settlement, reason: str) -> Settlement:
        """Butun hisob-kitobni bekor qiladi, xizmat «Yakunlangan» holatiga qaytadi."""
        ensure_can(actor, Capability.SETTLEMENTS_APPROVE)
        reason = ensure_reason(reason)
        service = lock_service(settlement.service_id)
        settlement = Settlement.objects.select_for_update().get(pk=settlement.pk)
        SettlementService._require_active(settlement)
        shares = list(settlement.shares.select_for_update(of=("self",)).select_related("recipient"))
        if any(share.paid_amount or share.reserved_amount for share in shares):
            raise InvalidState("Ulush bo'yicha to'lov bor. Avval to'lovlarni bekor qiling yoki tuzatish kiriting")

        entries = settlement.transactions.filter(
            bucket=Bucket.COMMISSION, reversal_of__isnull=True
        ).select_related("service")
        for entry in entries:
            TransactionService.reverse(actor, entry, reason)
        for share in shares:
            share.status = ShareStatus.CANCELLED
            share.save(update_fields=["status", "updated_at"])
        settlement.status = SettlementStatus.REVERSED
        settlement.reversed_by = actor
        settlement.reversed_at = timezone.now()
        settlement.reversal_reason = reason
        settlement.save(update_fields=["status", "reversed_by", "reversed_at", "reversal_reason"])
        service.status = ServiceStatus.COMPLETED
        service.save(update_fields=["status", "updated_at"])
        AuditService.record(
            actor,
            "settlement.reversed",
            settlement,
            old={"status": SettlementStatus.APPROVED},
            new={"status": SettlementStatus.REVERSED, "reason": reason},
        )
        NotificationService.settlement_reversed(service, shares, reason)
        return settlement

    @staticmethod
    def _require_active(settlement: Settlement) -> None:
        if settlement.status != SettlementStatus.APPROVED:
            raise InvalidState("Bu hisob-kitob bekor qilingan")

    @staticmethod
    def _share_amounts(settlement: Settlement) -> dict[str, Decimal]:
        return dict(settlement.shares.order_by().values_list("recipient_type", "amount"))

    @staticmethod
    def _apply_shares(settlement: Settlement, result: SettlementResult) -> list[SettlementShare]:
        """Ulushlarni yangi natijaga moslaydi. Berib bo'lingan puldan kam ulush qoldirmaydi."""
        service = settlement.service
        targets = [(RecipientType.ARTIST, service.artist.user, result.artist_share)]
        if service.producer:
            targets.append((RecipientType.PRODUCER, service.producer.user, result.producer_share))
        existing = {share.recipient_type: share for share in settlement.shares.select_for_update()}

        shares = []
        for recipient_type, recipient, amount in targets:
            share = existing.get(recipient_type)
            if share is None:
                if amount == ZERO:
                    continue
                share = SettlementShare(settlement=settlement, recipient_type=recipient_type, recipient=recipient)
            committed = share.paid_amount + share.reserved_amount
            if amount < committed:
                raise InvalidState(
                    f"{recipient.full_name} uchun {format_uzs(committed)} to'lov qilingan, "
                    f"yangi ulush esa {format_uzs(amount)}. Avval to'lovni bekor qiling"
                )
            share.amount = amount
            PaymentService.save_share(share)
            shares.append(share)
        return shares
