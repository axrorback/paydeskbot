from decimal import Decimal
from typing import TYPE_CHECKING

from django.db.models import DecimalField, OuterRef, Q, QuerySet, Subquery, Sum
from django.db.models.functions import Coalesce

from apps.accounts.capabilities import Role
from apps.services.models import Service, ServiceStatus
from apps.transactions.models import Bucket, Transaction

if TYPE_CHECKING:
    from apps.accounts.models import User

MONEY = DecimalField(max_digits=18, decimal_places=2)


def service_scope(user: "User", prefix: str = "") -> Q:
    """Obyekt darajasidagi ruxsat: foydalanuvchi qaysi xizmatlarga tegishli yozuvlarni ko'radi.

    `prefix` boshqa jadvaldan xizmatga boradigan yo'l, masalan "service__".
    """
    if user.role == Role.ADMIN:
        return Q()
    owner = "producer" if user.role == Role.PRODUCER else "artist"
    return Q(**{f"{prefix}{owner}__user": user}) & ~Q(**{f"{prefix}status": ServiceStatus.DRAFT})


def visible_services(user: "User") -> QuerySet[Service]:
    return Service.objects.filter(service_scope(user)).select_related("artist__user", "producer__user")


def _ledger_total(bucket: str) -> Coalesce:
    totals = (
        Transaction.objects.filter(service=OuterRef("pk"), bucket=bucket)
        .order_by()
        .values("service")
        .annotate(total=Sum("amount"))
        .values("total")
    )
    return Coalesce(Subquery(totals, output_field=MONEY), Decimal("0"), output_field=MONEY)


def with_totals(queryset: QuerySet[Service]) -> QuerySet[Service]:
    return queryset.annotate(
        received_amount=_ledger_total(Bucket.INCOME), expense_amount=_ledger_total(Bucket.EXPENSE)
    )


def lock_service(service_id: int) -> Service:
    """Xizmat puliga tegadigan har bir amal avval shu qatorni qulflaydi, shuning uchun ular navbat bilan o'tadi."""
    return (
        Service.objects.select_for_update(of=("self",))
        .select_related("artist__user", "producer__user")
        .get(pk=service_id)
    )
