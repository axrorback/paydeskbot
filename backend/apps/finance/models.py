from decimal import Decimal

from django.db import models
from django.db.models import Q

from apps.core.models import TimestampedModel
from apps.core.money import PercentField


class FinanceSettings(TimestampedModel):
    """Yagona yozuv (pk=1): yangi xizmatlar uchun standart kelishuv."""

    admin_percentage = PercentField(default=Decimal("10"))
    artist_percentage = PercentField(default=Decimal("60"))

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(id=1), name="finance_settings_singleton"),
            models.CheckConstraint(
                condition=Q(admin_percentage__range=(0, 100)) & Q(artist_percentage__range=(0, 100)),
                name="finance_settings_percent_range",
            ),
        ]

    @property
    def producer_percentage(self) -> Decimal:
        return Decimal("100") - self.artist_percentage
