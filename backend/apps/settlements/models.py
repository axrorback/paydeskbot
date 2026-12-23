from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import F, Q

from apps.core.models import TimestampedModel
from apps.core.money import MoneyField, PercentField


class SettlementStatus(models.TextChoices):
    APPROVED = "APPROVED", "Tasdiqlangan"
    REVERSED = "REVERSED", "Bekor qilingan"


class Settlement(models.Model):
    """Tasdiqlash paytidagi snapshot. Hisob raqamlari hech qachon qayta yozilmaydi."""

    service = models.ForeignKey("services.Service", on_delete=models.PROTECT, related_name="settlements")
    revision = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=10, choices=SettlementStatus.choices, default=SettlementStatus.APPROVED)

    gross_income = MoneyField()
    approved_expenses = MoneyField()
    net_profit = MoneyField()
    admin_percentage = PercentField()
    artist_percentage = PercentField()
    producer_percentage = PercentField()
    admin_commission = MoneyField()
    distributable_profit = MoneyField()
    artist_share = MoneyField()
    producer_share = MoneyField()

    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    approved_at = models.DateTimeField(auto_now_add=True)
    reversed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+"
    )
    reversed_at = models.DateTimeField(null=True)
    reversal_reason = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-id"]
        constraints = [
            models.UniqueConstraint(fields=["service", "revision"], name="settlement_revision_unique"),
            models.UniqueConstraint(
                fields=["service"], condition=Q(status="APPROVED"), name="settlement_one_active"
            ),
            models.CheckConstraint(
                condition=Q(net_profit=F("gross_income") - F("approved_expenses")),
                name="settlement_net_is_exact",
            ),
            models.CheckConstraint(
                condition=Q(
                    net_profit__gt=0,
                    net_profit=F("admin_commission") + F("artist_share") + F("producer_share"),
                )
                | Q(net_profit__lte=0, admin_commission=0, artist_share=0, producer_share=0),
                name="settlement_split_is_exact",
            ),
        ]


class RecipientType(models.TextChoices):
    ARTIST = "ARTIST", "San'atkor"
    PRODUCER = "PRODUCER", "Produser"


class ShareStatus(models.TextChoices):
    PENDING = "PENDING", "To'lanmagan"
    PARTIAL = "PARTIAL", "Qisman to'langan"
    PAID = "PAID", "To'langan"
    CANCELLED = "CANCELLED", "Bekor qilingan"


class SettlementShare(TimestampedModel):
    """San'atkor yoki produserga to'lanishi kerak bo'lgan joriy qarzdorlik."""

    settlement = models.ForeignKey(Settlement, on_delete=models.PROTECT, related_name="shares")
    recipient_type = models.CharField(max_length=8, choices=RecipientType.choices)
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="shares")
    amount = MoneyField("jami ulush (tuzatishlar bilan)")
    paid_amount = MoneyField("to'langan", default=Decimal("0"))
    reserved_amount = MoneyField("jarayondagi to'lovlar", default=Decimal("0"))
    status = models.CharField(max_length=10, choices=ShareStatus.choices, default=ShareStatus.PENDING)

    class Meta:
        ordering = ["-id"]
        constraints = [
            models.UniqueConstraint(fields=["settlement", "recipient_type"], name="share_unique_recipient"),
            models.CheckConstraint(
                condition=Q(amount__gte=0, paid_amount__gte=0, reserved_amount__gte=0),
                name="share_not_negative",
            ),
            models.CheckConstraint(
                condition=Q(amount__gte=F("paid_amount") + F("reserved_amount")), name="share_not_overpaid"
            ),
        ]

    @property
    def remaining(self) -> Decimal:
        return Decimal("0") if self.status == ShareStatus.CANCELLED else self.amount - self.paid_amount

    @property
    def available(self) -> Decimal:
        """Hali to'lov ochilmagan qoldiq."""
        return self.remaining - self.reserved_amount


class SettlementAdjustment(models.Model):
    """Tasdiqlangan hisob-kitobga tuzatish: kech kelgan tushum yoki xarajat farqi."""

    settlement = models.ForeignKey(Settlement, on_delete=models.PROTECT, related_name="adjustments")
    gross_delta = MoneyField(default=Decimal("0"))
    expense_delta = MoneyField(default=Decimal("0"))
    commission_delta = MoneyField()
    artist_delta = MoneyField()
    producer_delta = MoneyField()
    reason = models.CharField(max_length=300)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    idempotency_key = models.CharField(max_length=64)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["created_by", "idempotency_key"], name="adjustment_idempotent"),
            models.CheckConstraint(condition=~Q(gross_delta=0, expense_delta=0), name="adjustment_not_empty"),
        ]
