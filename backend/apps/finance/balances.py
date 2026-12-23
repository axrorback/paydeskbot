"""San'atkor va produserlar bo'yicha yig'ma ko'rsatkichlar."""

from decimal import Decimal
from typing import TYPE_CHECKING

from django.db.models import F, OuterRef, Q, QuerySet, Subquery, Sum
from django.db.models.functions import Coalesce

from apps.services.selectors import MONEY, service_scope
from apps.settlements.models import RecipientType, SettlementShare, ShareStatus
from apps.transactions.models import Bucket, Transaction

if TYPE_CHECKING:
    from apps.accounts.models import User

ZERO = Decimal("0")


def _ledger(viewer: "User", path: str, bucket: str) -> Coalesce:
    rows = (
        Transaction.objects.filter(service_scope(viewer, "service__"), bucket=bucket)
        .filter(**{path: OuterRef("pk")})
        .order_by()
        .values(path)
        .annotate(total=Sum("amount"))
        .values("total")
    )
    return Coalesce(Subquery(rows, output_field=MONEY), ZERO, output_field=MONEY)


def _shares(recipient_type: str, column: str) -> Coalesce:
    rows = (
        SettlementShare.objects.filter(recipient=OuterRef("user_id"), recipient_type=recipient_type)
        .exclude(status=ShareStatus.CANCELLED)
        .order_by()
        .values("recipient")
        .annotate(total=Sum(column))
        .values("total")
    )
    return Coalesce(Subquery(rows, output_field=MONEY), ZERO, output_field=MONEY)


def _with_balance(queryset: QuerySet, viewer: "User", path: str, recipient_type: str) -> QuerySet:
    return queryset.annotate(
        gross_income=_ledger(viewer, path, Bucket.INCOME),
        approved_expenses=_ledger(viewer, path, Bucket.EXPENSE),
        earned=_shares(recipient_type, "amount"),
        paid=_shares(recipient_type, "paid_amount"),
    ).annotate(
        net_profit=F("gross_income") - F("approved_expenses"),
        outstanding=F("earned") - F("paid"),
    )


def with_artist_balance(queryset: QuerySet, viewer: "User") -> QuerySet:
    """Produser faqat o'zi qatnashgan xizmatlar tushumini ko'radi."""
    return _with_balance(queryset, viewer, "service__artist", RecipientType.ARTIST)


def with_producer_balance(queryset: QuerySet, viewer: "User") -> QuerySet:
    return _with_balance(queryset, viewer, "service__producer", RecipientType.PRODUCER)


def visible_shares(user: "User") -> QuerySet[SettlementShare]:
    scope = Q() if user.is_admin else Q(recipient=user)
    return SettlementShare.objects.filter(scope).select_related(
        "recipient", "settlement__service__artist__user", "settlement__service__producer__user"
    )
