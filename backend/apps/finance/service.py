from decimal import Decimal
from typing import TYPE_CHECKING

from django.db import transaction

from apps.audit.service import AuditService, snapshot
from apps.core.money import HUNDRED, require_percent
from apps.finance.calculator import SplitTerms
from apps.finance.models import FinanceSettings

if TYPE_CHECKING:
    from apps.accounts.models import User
    from apps.artists.models import Artist
    from apps.producers.models import Producer

_FIELDS = ["admin_percentage", "artist_percentage"]


class FinanceSettingsService:
    @staticmethod
    def get() -> FinanceSettings:
        return FinanceSettings.objects.get_or_create(pk=1)[0]

    @staticmethod
    @transaction.atomic
    def update(actor: "User", *, admin_percentage: Decimal, artist_percentage: Decimal) -> FinanceSettings:
        """Faqat keyin yaratiladigan xizmatlarga ta'sir qiladi: har bir xizmat o'z foizini saqlaydi."""
        FinanceSettingsService.get()
        config = FinanceSettings.objects.select_for_update().get(pk=1)
        old = snapshot(config, _FIELDS)
        config.admin_percentage = require_percent(admin_percentage, "admin_percentage")
        config.artist_percentage = require_percent(artist_percentage, "artist_percentage")
        config.save()
        AuditService.record(actor, "settings.updated", config, old=old, new=snapshot(config, _FIELDS))
        return config


class AgreementService:
    @staticmethod
    def resolve(
        artist: "Artist",
        producer: "Producer | None",
        *,
        admin_percentage: Decimal | None = None,
        artist_percentage: Decimal | None = None,
        producer_percentage: Decimal | None = None,
    ) -> SplitTerms:
        """Ustuvorlik: xizmatdagi kelishuv, san'atkor, produser, tizim standarti."""
        config = FinanceSettingsService.get()
        admin = config.admin_percentage if admin_percentage is None else admin_percentage

        if artist_percentage is None and producer_percentage is not None:
            artist_percentage = HUNDRED - producer_percentage
        if producer is None:
            artist_percentage = HUNDRED if artist_percentage is None else artist_percentage
            return SplitTerms(admin, artist_percentage, HUNDRED - artist_percentage)
        if artist_percentage is None:
            if artist.default_percentage is not None:
                artist_percentage = artist.default_percentage
            elif producer.default_percentage is not None:
                artist_percentage = HUNDRED - producer.default_percentage
            else:
                artist_percentage = config.artist_percentage
        if producer_percentage is None:
            producer_percentage = HUNDRED - artist_percentage
        return SplitTerms(admin, artist_percentage, producer_percentage)
