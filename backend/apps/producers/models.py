from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.models import TimestampedModel
from apps.core.money import PercentField


class Producer(TimestampedModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="producer")
    default_percentage = PercentField("kelishilgan ulush", null=True, blank=True)

    class Meta:
        ordering = ["user__full_name", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(default_percentage__isnull=True) | Q(default_percentage__range=(0, 100)),
                name="producer_percentage_range",
            )
        ]

    def __str__(self) -> str:
        return self.user.full_name
