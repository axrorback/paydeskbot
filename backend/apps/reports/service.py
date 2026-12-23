"""Hisobot va dashboard ma'lumotlari.

Tushum, xarajat va komissiya ledgerdan (haqiqiy pul harakati sanasi bo'yicha), ulushlar esa
hisob-kitob tasdiqlangan sana bo'yicha olinadi. Har bir so'rov foydalanuvchi ko'rish doirasi
bilan cheklanadi.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from django.db.models import Count, F, Q, QuerySet, Sum
from django.db.models.functions import TruncDay, TruncMonth, TruncWeek, TruncYear
from django.utils import timezone

from apps.core.exceptions import InvalidInput
from apps.expenses.models import Expense, ExpenseCategory, ExpenseStatus
from apps.finance.balances import visible_shares
from apps.services.models import Service, ServiceStatus, ServiceType
from apps.services.selectors import service_scope, visible_services, with_totals
from apps.settlements.models import RecipientType, ShareStatus
from apps.transactions.models import Bucket, Transaction
from apps.transactions.selectors import visible_transactions

if TYPE_CHECKING:
    from apps.accounts.models import User

ZERO = Decimal("0")
TOP_LIMIT = 5
RECENT_LIMIT = 5
UNPAID_LIMIT = 200
MAX_POINTS = 400

_TRUNC = {"day": TruncDay, "week": TruncWeek, "month": TruncMonth, "year": TruncYear}
_INCOME = Sum("amount", filter=Q(bucket=Bucket.INCOME), default=ZERO)
_EXPENSE = Sum("amount", filter=Q(bucket=Bucket.EXPENSE), default=ZERO)


@dataclass(frozen=True)
class ReportFilter:
    date_from: date
    date_to: date
    artist_id: int | None = None
    granularity: str = "month"

    def __post_init__(self) -> None:
        if self.date_from > self.date_to:
            raise InvalidInput("Boshlanish sanasi tugash sanasidan keyin", field="date_from")
        days = (self.date_to - self.date_from).days + 1
        if days / {"day": 1, "week": 7, "month": 28, "year": 365}[self.granularity] > MAX_POINTS:
            raise InvalidInput("Bu oraliq uchun kattaroq davr birligini tanlang", field="granularity")


def _next(start: date, granularity: str) -> date:
    if granularity == "day":
        return start + timedelta(days=1)
    if granularity == "week":
        return start + timedelta(days=7)
    if granularity == "year":
        return date(start.year + 1, 1, 1)
    return date(start.year + start.month // 12, start.month % 12 + 1, 1)


def _floor(value: date, granularity: str) -> date:
    if granularity == "week":
        return value - timedelta(days=value.weekday())
    if granularity == "month":
        return value.replace(day=1)
    if granularity == "year":
        return value.replace(month=1, day=1)
    return value


class ReportService:
    def __init__(self, user: "User") -> None:
        self.user = user

    # --- Hisobot ------------------------------------------------------------------------

    def build(self, filters: ReportFilter) -> dict[str, Any]:
        ledger = self._ledger(filters)
        report: dict[str, Any] = {
            "date_from": filters.date_from,
            "date_to": filters.date_to,
            "granularity": filters.granularity,
            "summary": self._summary(ledger, filters),
            "series": self._series(ledger, filters),
            "by_artist": self._by(ledger, "service__artist", "service__artist__user__full_name"),
            "by_type": self._by_type(ledger),
            "by_category": self._by_category(filters),
            "services": self._service_stats(filters),
            "unpaid": self._unpaid(filters),
        }
        if self.user.is_admin:
            with_producer = ledger.filter(service__producer__isnull=False)
            report["by_producer"] = self._by(
                with_producer, "service__producer", "service__producer__user__full_name"
            )
        return report

    # --- Dashboard ----------------------------------------------------------------------

    def dashboard(self) -> dict[str, Any]:
        today = timezone.localdate()
        month_start = today.replace(day=1)
        year_start = _floor(today, "month")
        for _ in range(11):
            year_start = _floor(year_start - timedelta(days=1), "month")

        ledger = self._scoped_ledger()
        months = ReportFilter(year_start, today, granularity="month")
        last_year = ledger.filter(occurred_on__range=(year_start, today))
        data: dict[str, Any] = {
            "totals": self._totals(ledger) | self._share_totals(),
            "today_income": self._totals(ledger.filter(occurred_on=today))["gross_income"],
            "month_income": self._totals(ledger.filter(occurred_on__range=(month_start, today)))["gross_income"],
            "monthly": self._series(last_year, months),
            "by_type": self._by_type(last_year),
            "recent_services": self._recent_services(),
            "recent_transactions": visible_transactions(self.user)[:RECENT_LIMIT],
        }
        if not self.user.is_artist:
            data["top_artists"] = self._by(last_year, "service__artist", "service__artist__user__full_name")[
                :TOP_LIMIT
            ]
            data["pending_expenses"] = self._pending_expenses()
        if self.user.is_admin:
            data["awaiting_settlement"] = Service.objects.filter(
                status__in=[ServiceStatus.COMPLETED, ServiceStatus.SETTLEMENT_PENDING]
            ).count()
        return data

    # --- Ichki hisoblar -----------------------------------------------------------------

    def _scoped_ledger(self) -> QuerySet[Transaction]:
        return Transaction.objects.filter(service_scope(self.user, "service__")).order_by()

    def _ledger(self, filters: ReportFilter) -> QuerySet[Transaction]:
        rows = self._scoped_ledger().filter(occurred_on__range=(filters.date_from, filters.date_to))
        return rows.filter(service__artist=filters.artist_id) if filters.artist_id else rows

    def _totals(self, ledger: QuerySet[Transaction]) -> dict[str, Decimal]:
        row = ledger.aggregate(
            gross=_INCOME,
            expenses=_EXPENSE,
            commission=Sum("amount", filter=Q(bucket=Bucket.COMMISSION), default=ZERO),
        )
        totals = {
            "gross_income": row["gross"],
            "approved_expenses": row["expenses"],
            "net_profit": row["gross"] - row["expenses"],
        }
        if self.user.is_admin:
            totals["admin_commission"] = row["commission"]
        return totals

    def _share_totals(self, filters: ReportFilter | None = None) -> dict[str, Decimal]:
        """Administrator uchun ikkala tomon, qolganlar uchun faqat o'z ulushi."""
        shares = visible_shares(self.user).exclude(status=ShareStatus.CANCELLED).order_by()
        if filters:
            shares = shares.filter(settlement__approved_at__date__range=(filters.date_from, filters.date_to))
            if filters.artist_id:
                shares = shares.filter(settlement__service__artist=filters.artist_id)
        row = shares.aggregate(
            artist=Sum("amount", filter=Q(recipient_type=RecipientType.ARTIST), default=ZERO),
            producer=Sum("amount", filter=Q(recipient_type=RecipientType.PRODUCER), default=ZERO),
            earned=Sum("amount", default=ZERO),
            paid=Sum("paid_amount", default=ZERO),
        )
        totals = {"earned": row["earned"], "paid": row["paid"], "outstanding": row["earned"] - row["paid"]}
        if self.user.is_admin:
            totals |= {"artist_total": row["artist"], "producer_total": row["producer"]}
        return totals

    def _summary(self, ledger: QuerySet[Transaction], filters: ReportFilter) -> dict[str, Decimal]:
        return self._totals(ledger) | self._share_totals(filters)

    @staticmethod
    def _series(ledger: QuerySet[Transaction], filters: ReportFilter) -> list[dict[str, Any]]:
        """Bo'sh davrlar ham nol bilan qaytadi, aks holda grafik tishlab ketadi."""
        trunc = _TRUNC[filters.granularity]
        rows = (
            ledger.annotate(period=trunc("occurred_on"))
            .values("period")
            .annotate(income=_INCOME, expenses=_EXPENSE)
        )
        found = {row["period"]: row for row in rows}
        series, cursor = [], _floor(filters.date_from, filters.granularity)
        while cursor <= filters.date_to:
            row = found.get(cursor, {"income": ZERO, "expenses": ZERO})
            series.append(
                {
                    "period": cursor,
                    "income": row["income"],
                    "expenses": row["expenses"],
                    "net": row["income"] - row["expenses"],
                }
            )
            cursor = _next(cursor, filters.granularity)
        return series

    @staticmethod
    def _by(ledger: QuerySet[Transaction], key: str, name: str) -> list[dict[str, Any]]:
        rows = (
            ledger.filter(bucket__in=[Bucket.INCOME, Bucket.EXPENSE])
            .values(key=F(key), name=F(name))
            .annotate(income=_INCOME, expenses=_EXPENSE, services=Count("service", distinct=True))
            .order_by("-income", "name")
        )
        return [
            {
                "id": row["key"],
                "name": row["name"],
                "income": row["income"],
                "expenses": row["expenses"],
                "net": row["income"] - row["expenses"],
                "services": row["services"],
            }
            for row in rows
        ]

    @staticmethod
    def _by_type(ledger: QuerySet[Transaction]) -> list[dict[str, Any]]:
        rows = (
            ledger.filter(bucket=Bucket.INCOME)
            .values(kind=F("service__service_type"))
            .annotate(income=Sum("amount"), services=Count("service", distinct=True))
            .order_by("-income")
        )
        return [
            {
                "type": row["kind"],
                "name": ServiceType(row["kind"]).label,
                "income": row["income"],
                "services": row["services"],
            }
            for row in rows
        ]

    def _by_category(self, filters: ReportFilter) -> list[dict[str, Any]]:
        expenses = Expense.objects.filter(
            service_scope(self.user, "service__"),
            status=ExpenseStatus.APPROVED,
            spent_on__range=(filters.date_from, filters.date_to),
        )
        if filters.artist_id:
            expenses = expenses.filter(service__artist=filters.artist_id)
        rows = expenses.order_by().values("category").annotate(amount=Sum("amount"), count=Count("id"))
        rows = sorted(rows, key=lambda row: row["amount"], reverse=True)
        return [row | {"name": ExpenseCategory(row["category"]).label} for row in rows]

    def _service_stats(self, filters: ReportFilter) -> dict[str, Any]:
        services = visible_services(self.user).filter(event_date__range=(filters.date_from, filters.date_to))
        if filters.artist_id:
            services = services.filter(artist=filters.artist_id)
        counts = dict(services.order_by().values_list("status").annotate(count=Count("id")))
        return {
            "total": sum(counts.values()),
            "agreed_amount": services.aggregate(total=Sum("agreed_amount", default=ZERO))["total"],
            "by_status": [
                {"status": status.value, "name": status.label, "count": counts[status.value]}
                for status in ServiceStatus
                if status.value in counts
            ],
        }

    def _unpaid(self, filters: ReportFilter) -> list[dict[str, Any]]:
        """Hozirgi qarzdorlik. Sana oralig'iga bog'liq emas: eski qarz ham qarz."""
        shares = visible_shares(self.user).filter(status__in=[ShareStatus.PENDING, ShareStatus.PARTIAL])
        if filters.artist_id:
            shares = shares.filter(settlement__service__artist=filters.artist_id)
        return [
            {
                "share": share.pk,
                "recipient": share.recipient.full_name,
                "recipient_type": share.recipient_type,
                "service": share.settlement.service.title,
                "amount": share.amount,
                "paid": share.paid_amount,
                "remaining": share.remaining,
            }
            for share in shares.order_by("created_at")[:UNPAID_LIMIT]
        ]

    def _recent_services(self) -> Iterable[Service]:
        return with_totals(visible_services(self.user)).order_by("-created_at")[:RECENT_LIMIT]

    def _pending_expenses(self) -> int:
        expenses = Expense.objects.filter(service_scope(self.user, "service__"), status=ExpenseStatus.PENDING)
        return expenses.count()
