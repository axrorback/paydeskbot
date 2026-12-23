from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.models import TimestampedModel
from apps.core.money import MoneyField


class PaymentKind(models.TextChoices):
    INCOME = "INCOME", "Tushum"
    REFUND = "REFUND", "Qaytarish"
    PAYOUT = "PAYOUT", "Ulush to'lovi"


class PaymentStatus(models.TextChoices):
    PENDING = "PENDING", "Jarayonda"
    PAID = "PAID", "To'langan"
    FAILED = "FAILED", "Amalga oshmadi"
    CANCELLED = "CANCELLED", "Bekor qilingan"


class PaymentMethod(models.TextChoices):
    CASH = "CASH", "Naqd"
    CARD = "CARD", "Karta"
    BANK_TRANSFER = "BANK_TRANSFER", "Bank o'tkazmasi"
    OTHER = "OTHER", "Boshqa"


class Payment(TimestampedModel):
    """Bitta to'lov hujjati. Holati o'zgarishi mumkin, uning ledgerdagi izi esa o'zgarmaydi."""

    kind = models.CharField(max_length=8, choices=PaymentKind.choices)
    status = models.CharField(max_length=10, choices=PaymentStatus.choices, db_index=True)
    service = models.ForeignKey("services.Service", on_delete=models.PROTECT, related_name="payments")
    share = models.ForeignKey(
        "settlements.SettlementShare", null=True, on_delete=models.PROTECT, related_name="payments"
    )
    amount = MoneyField()
    method = models.CharField(max_length=16, choices=PaymentMethod.choices)
    paid_on = models.DateField()
    note = models.CharField(max_length=300, blank=True)
    status_reason = models.CharField(max_length=300, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    idempotency_key = models.CharField(max_length=64)

    class Meta:
        ordering = ["-id"]
        constraints = [
            models.UniqueConstraint(fields=["created_by", "idempotency_key"], name="payment_idempotent"),
            models.CheckConstraint(condition=Q(amount__gt=0), name="payment_amount_positive"),
            models.CheckConstraint(
                condition=Q(kind="PAYOUT", share__isnull=False) | (~Q(kind="PAYOUT") & Q(share__isnull=True)),
                name="payment_share_only_for_payout",
            ),
        ]


class TransactionType(models.TextChoices):
    INCOME = "INCOME", "Tushum"
    EXPENSE = "EXPENSE", "Xarajat"
    ADMIN_COMMISSION = "ADMIN_COMMISSION", "Administrator komissiyasi"
    ARTIST_PAYOUT = "ARTIST_PAYOUT", "San'atkorga to'lov"
    PRODUCER_PAYOUT = "PRODUCER_PAYOUT", "Produserga to'lov"
    ADJUSTMENT = "ADJUSTMENT", "Tuzatish"
    REFUND = "REFUND", "Qaytarish"


class Bucket(models.TextChoices):
    """Yozuv qaysi ko'rsatkichni o'zgartiradi. Hisobotlar shu ustun bo'yicha yig'iladi."""

    INCOME = "INCOME", "Tushum"
    EXPENSE = "EXPENSE", "Xarajat"
    COMMISSION = "COMMISSION", "Komissiya"
    ARTIST_PAYOUT = "ARTIST_PAYOUT", "San'atkorga to'langan"
    PRODUCER_PAYOUT = "PRODUCER_PAYOUT", "Produserga to'langan"


class Transaction(models.Model):
    """Ledger yozuvi. Append-only: xato teskari yozuv bilan tuzatiladi (baza triggeri himoyalaydi)."""

    type = models.CharField(max_length=16, choices=TransactionType.choices, db_index=True)
    bucket = models.CharField(max_length=16, choices=Bucket.choices)
    amount = MoneyField("ishorali summa")
    service = models.ForeignKey("services.Service", on_delete=models.PROTECT, related_name="transactions")
    payment = models.ForeignKey(Payment, null=True, on_delete=models.PROTECT, related_name="transactions")
    expense = models.ForeignKey(
        "expenses.Expense", null=True, on_delete=models.PROTECT, related_name="transactions"
    )
    settlement = models.ForeignKey(
        "settlements.Settlement", null=True, on_delete=models.PROTECT, related_name="transactions"
    )
    adjustment = models.ForeignKey(
        "settlements.SettlementAdjustment", null=True, on_delete=models.PROTECT, related_name="transactions"
    )
    reversal_of = models.OneToOneField(
        "self", null=True, on_delete=models.PROTECT, related_name="reversed_by_entry"
    )
    occurred_on = models.DateField(db_index=True)
    note = models.CharField(max_length=300, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
        indexes = [models.Index(fields=["bucket", "occurred_on"])]
        constraints = [
            models.CheckConstraint(condition=~Q(amount=0), name="transaction_amount_not_zero"),
            models.UniqueConstraint(
                fields=["expense"], condition=Q(type="EXPENSE"), name="transaction_expense_once"
            ),
            models.UniqueConstraint(
                fields=["payment"],
                condition=Q(payment__isnull=False, reversal_of__isnull=True),
                name="transaction_payment_once",
            ),
            models.UniqueConstraint(
                fields=["settlement"], condition=Q(type="ADMIN_COMMISSION"), name="transaction_commission_once"
            ),
        ]
