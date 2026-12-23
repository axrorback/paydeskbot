from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from django.core.files.base import ContentFile
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction
from django.utils import timezone

from apps.accounts.capabilities import Capability
from apps.audit.service import AuditService, snapshot
from apps.core.exceptions import AccessDenied, InvalidState
from apps.core.guards import ensure_can, ensure_not_future, ensure_reason, find_replay
from apps.core.money import require_positive
from apps.core.uploads import clean_upload
from apps.expenses.models import Expense, ExpenseStatus
from apps.notifications.service import NotificationService
from apps.services.models import OPEN_STATUSES, Service
from apps.services.selectors import lock_service, visible_services
from apps.transactions.models import Bucket, TransactionType
from apps.transactions.service import TransactionService

if TYPE_CHECKING:
    from apps.accounts.models import User

_AUDIT_FIELDS = ["service", "title", "category", "amount", "spent_on", "note", "status", "decision_reason"]


class ExpenseService:
    @staticmethod
    @transaction.atomic
    def submit(
        actor: "User",
        service: Service,
        *,
        idempotency_key: str,
        title: str,
        category: str,
        amount: Decimal,
        spent_on: date,
        note: str = "",
        receipt: UploadedFile | None = None,
        approve: bool = False,
    ) -> Expense:
        """Xarajat kutish holatida yaratiladi. `approve` faqat tasdiqlash huquqi borlar uchun."""
        ensure_can(actor, Capability.EXPENSES_SUBMIT)
        if approve:
            ensure_can(actor, Capability.EXPENSES_APPROVE)
        if not visible_services(actor).filter(pk=service.pk).exists():
            raise AccessDenied("Bu xizmat sizga biriktirilmagan")
        require_positive(amount)
        ensure_not_future(spent_on, "spent_on")
        content: ContentFile | None = clean_upload(receipt, field="receipt") if receipt else None

        service = lock_service(service.pk)
        replay = find_replay(
            Expense,
            owner={"submitted_by": actor},
            key=idempotency_key,
            expected={"service_id": service.pk, "amount": amount, "category": category, "title": title},
        )
        if replay:
            return replay
        ExpenseService._require_open(service)
        expense = Expense.objects.create(
            service=service,
            title=title,
            category=category,
            amount=amount,
            spent_on=spent_on,
            note=note,
            receipt=content or "",
            submitted_by=actor,
            idempotency_key=idempotency_key,
        )
        AuditService.record(actor, "expense.submitted", expense, new=snapshot(expense, _AUDIT_FIELDS))
        if approve:
            ExpenseService._approve(actor, expense)
        else:
            NotificationService.expense_submitted(expense)
        return expense

    @staticmethod
    @transaction.atomic
    def approve(actor: "User", expense: Expense) -> Expense:
        ensure_can(actor, Capability.EXPENSES_APPROVE)
        expense = ExpenseService._lock(expense, ExpenseStatus.PENDING)
        ExpenseService._approve(actor, expense)
        NotificationService.expense_reviewed(expense, actor)
        return expense

    @staticmethod
    @transaction.atomic
    def reject(actor: "User", expense: Expense, reason: str) -> Expense:
        ensure_can(actor, Capability.EXPENSES_APPROVE)
        expense = ExpenseService._lock(expense, ExpenseStatus.PENDING)
        ExpenseService._decide(actor, expense, ExpenseStatus.REJECTED, "expense.rejected", ensure_reason(reason))
        NotificationService.expense_reviewed(expense, actor)
        return expense

    @staticmethod
    @transaction.atomic
    def cancel(actor: "User", expense: Expense, reason: str) -> Expense:
        """Kutilayotganini kiritgan odam qaytarib olishi mumkin, tasdiqlanganini esa faqat tasdiqlovchi."""
        reason = ensure_reason(reason)
        expense = ExpenseService._lock(expense, ExpenseStatus.PENDING, ExpenseStatus.APPROVED)
        was_approved = expense.status == ExpenseStatus.APPROVED
        if was_approved or expense.submitted_by_id != actor.pk:
            ensure_can(actor, Capability.EXPENSES_APPROVE)
        if was_approved:
            entry = expense.transactions.get(reversal_of__isnull=True)
            TransactionService.reverse(actor, entry, reason)
        ExpenseService._decide(actor, expense, ExpenseStatus.CANCELLED, "expense.cancelled", reason)
        if was_approved:
            NotificationService.expense_reviewed(expense, actor)
        return expense

    @staticmethod
    def _approve(actor: "User", expense: Expense) -> None:
        ExpenseService._decide(actor, expense, ExpenseStatus.APPROVED, "expense.approved", "")
        TransactionService.post(
            actor,
            type=TransactionType.EXPENSE,
            bucket=Bucket.EXPENSE,
            amount=expense.amount,
            service=expense.service,
            expense=expense,
            occurred_on=expense.spent_on,
            note=expense.title,
        )

    @staticmethod
    def _decide(actor: "User", expense: Expense, status: str, action: str, reason: str) -> None:
        old_status = expense.status
        expense.status = status
        expense.reviewed_by = actor
        expense.reviewed_at = timezone.now()
        expense.decision_reason = reason
        expense.save()
        AuditService.record(
            actor, action, expense, old={"status": old_status}, new={"status": status, "reason": reason}
        )

    @staticmethod
    def _lock(expense: Expense, *allowed: str) -> Expense:
        service = lock_service(expense.service_id)
        expense = Expense.objects.select_for_update().get(pk=expense.pk)
        if expense.status not in allowed:
            raise InvalidState(f"Xarajat allaqachon ko'rib chiqilgan: {expense.get_status_display()}")
        ExpenseService._require_open(service)
        expense.service = service
        return expense

    @staticmethod
    def _require_open(service: Service) -> None:
        if service.status not in OPEN_STATUSES:
            raise InvalidState(
                f"Xizmat «{service.get_status_display()}» holatida, xarajatlarni o'zgartirib bo'lmaydi"
            )
