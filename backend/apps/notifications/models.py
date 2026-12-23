from django.conf import settings
from django.db import models
from django.db.models import Q


class NotificationKind(models.TextChoices):
    SERVICE = "SERVICE", "Xizmat"
    EXPENSE_REVIEW = "EXPENSE_REVIEW", "Tasdiqlanadigan xarajat"
    EXPENSE = "EXPENSE", "Xarajat"
    SETTLEMENT = "SETTLEMENT", "Hisob-kitob"
    PAYMENT = "PAYMENT", "To'lov"


class DeliveryStatus(models.TextChoices):
    PENDING = "PENDING", "Navbatda"
    SENT = "SENT", "Yuborilgan"
    FAILED = "FAILED", "Yuborilmadi"
    SKIPPED = "SKIPPED", "Faqat ilovada"


class Notification(models.Model):
    """Ilova ichidagi xabarnoma va Telegram uchun outbox yozuvi."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=16, choices=NotificationKind.choices)
    text = models.CharField(max_length=1000)
    service = models.ForeignKey("services.Service", null=True, on_delete=models.PROTECT, related_name="+")
    expense = models.ForeignKey("expenses.Expense", null=True, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True)

    delivery_status = models.CharField(
        max_length=8, choices=DeliveryStatus.choices, default=DeliveryStatus.PENDING
    )
    attempts = models.PositiveSmallIntegerField(default=0)
    next_attempt_at = models.DateTimeField(null=True)
    sent_at = models.DateTimeField(null=True)
    last_error = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-id"]
        indexes = [
            models.Index(
                fields=["next_attempt_at"], condition=Q(delivery_status="PENDING"), name="notification_due"
            ),
            models.Index(fields=["user", "read_at"]),
        ]
