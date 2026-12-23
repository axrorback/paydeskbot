from django.conf import settings
from django.db import models
from django.db.models import F, Q

from apps.accounts.models import phone_validator
from apps.core.models import TimestampedModel
from apps.core.money import MoneyField, PercentField


class ServiceType(models.TextChoices):
    WEDDING = "WEDDING", "To'y"
    BIRROV = "BIRROV", "Birrov"
    CONCERT = "CONCERT", "Konsert"
    PRIVATE_EVENT = "PRIVATE_EVENT", "Xususiy tadbir"
    OTHER = "OTHER", "Boshqa"


class ServiceStatus(models.TextChoices):
    DRAFT = "DRAFT", "Qoralama"
    CONFIRMED = "CONFIRMED", "Tasdiqlangan"
    IN_PROGRESS = "IN_PROGRESS", "Jarayonda"
    COMPLETED = "COMPLETED", "Yakunlangan"
    CANCELLED = "CANCELLED", "Bekor qilingan"
    SETTLEMENT_PENDING = "SETTLEMENT_PENDING", "Hisob-kitob kutilmoqda"
    SETTLED = "SETTLED", "Hisob-kitob qilingan"


# Pul va xarajat kiritish mumkin bo'lgan holatlar.
OPEN_STATUSES = frozenset({ServiceStatus.CONFIRMED, ServiceStatus.IN_PROGRESS, ServiceStatus.COMPLETED})


class Service(TimestampedModel):
    title = models.CharField("xizmat nomi", max_length=200)
    service_type = models.CharField(max_length=16, choices=ServiceType.choices)
    status = models.CharField(
        max_length=20, choices=ServiceStatus.choices, default=ServiceStatus.DRAFT, db_index=True
    )
    artist = models.ForeignKey("artists.Artist", on_delete=models.PROTECT, related_name="services")
    producer = models.ForeignKey(
        "producers.Producer", null=True, blank=True, on_delete=models.PROTECT, related_name="services"
    )
    client_name = models.CharField("buyurtmachi", max_length=150)
    client_phone = models.CharField(max_length=16, blank=True, validators=[phone_validator])
    location = models.CharField("manzil", max_length=300, blank=True)
    event_date = models.DateField("tadbir sanasi", db_index=True)
    agreed_amount = MoneyField("kelishilgan summa")
    notes = models.TextField(blank=True, max_length=4000)
    cancel_reason = models.CharField(max_length=300, blank=True)

    # Kelishuv xizmat yaratilganda muhrlanadi: standart foiz o'zgarsa ham eski xizmat o'zgarmaydi.
    admin_percentage = PercentField()
    artist_percentage = PercentField()
    producer_percentage = PercentField()

    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    idempotency_key = models.CharField(max_length=64)

    class Meta:
        ordering = ["-event_date", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["created_by", "idempotency_key"], name="service_idempotent"),
            models.CheckConstraint(condition=Q(agreed_amount__gt=0), name="service_agreed_positive"),
            models.CheckConstraint(
                condition=Q(admin_percentage__range=(0, 100))
                & Q(artist_percentage__range=(0, 100))
                & Q(producer_percentage__range=(0, 100)),
                name="service_percent_range",
            ),
            models.CheckConstraint(
                condition=Q(artist_percentage=100 - F("producer_percentage")), name="service_split_is_100"
            ),
            models.CheckConstraint(
                condition=Q(producer__isnull=False) | Q(producer_percentage=0),
                name="service_no_producer_no_share",
            ),
            models.CheckConstraint(condition=Q(status__in=ServiceStatus.values), name="service_status_valid"),
        ]

    def __str__(self) -> str:
        return self.title


class ServiceAttachment(models.Model):
    service = models.ForeignKey(Service, on_delete=models.PROTECT, related_name="attachments")
    file = models.FileField(upload_to="services/")
    name = models.CharField(max_length=150)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
