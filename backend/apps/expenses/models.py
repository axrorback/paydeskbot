from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.models import TimestampedModel
from apps.core.money import MoneyField


class ExpenseCategory(models.TextChoices):
    TRANSPORT = "TRANSPORT", "Transport"
    FOOD = "FOOD", "Ovqatlanish"
    MUSICIANS = "MUSICIANS", "Musiqachilar"
    EQUIPMENT = "EQUIPMENT", "Texnika"
    HOTEL = "HOTEL", "Mehmonxona"
    ADVERTISING = "ADVERTISING", "Reklama"
    OTHER = "OTHER", "Boshqa"


class ExpenseStatus(models.TextChoices):
    PENDING = "PENDING", "Tasdiqlanishi kutilmoqda"
    APPROVED = "APPROVED", "Tasdiqlangan"
    REJECTED = "REJECTED", "Rad etilgan"
    CANCELLED = "CANCELLED", "Bekor qilingan"


class Expense(TimestampedModel):
    service = models.ForeignKey("services.Service", on_delete=models.PROTECT, related_name="expenses")
    title = models.CharField("xarajat nomi", max_length=150)
    category = models.CharField(max_length=12, choices=ExpenseCategory.choices)
    amount = MoneyField()
    spent_on = models.DateField("sana")
    note = models.CharField("izoh", max_length=1000, blank=True)
    receipt = models.FileField(upload_to="receipts/", blank=True)
    status = models.CharField(
        max_length=10, choices=ExpenseStatus.choices, default=ExpenseStatus.PENDING, db_index=True
    )
    submitted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    decision_reason = models.CharField(max_length=300, blank=True)
    idempotency_key = models.CharField(max_length=64)

    class Meta:
        ordering = ["-id"]
        constraints = [
            models.UniqueConstraint(fields=["submitted_by", "idempotency_key"], name="expense_idempotent"),
            models.CheckConstraint(condition=Q(amount__gt=0), name="expense_amount_positive"),
        ]

    def __str__(self) -> str:
        return self.title
