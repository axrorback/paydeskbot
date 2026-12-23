"""Foyda taqsimotining yagona formulasi. Baza va framework haqida hech narsa bilmaydi."""

from dataclasses import dataclass
from decimal import Decimal

from apps.core.exceptions import InvalidInput
from apps.core.money import HUNDRED, ZERO, require_percent, require_whole, round_money


@dataclass(frozen=True)
class SplitTerms:
    admin_percentage: Decimal
    artist_percentage: Decimal
    producer_percentage: Decimal

    def __post_init__(self) -> None:
        require_percent(self.admin_percentage, "admin_percentage")
        require_percent(self.artist_percentage, "artist_percentage")
        require_percent(self.producer_percentage, "producer_percentage")
        if self.artist_percentage + self.producer_percentage != HUNDRED:
            raise InvalidInput(
                "San'atkor va produser foizlari yig'indisi 100% bo'lishi kerak",
                field="artist_percentage",
            )


@dataclass(frozen=True)
class SettlementResult:
    gross_income: Decimal
    approved_expenses: Decimal
    net_profit: Decimal
    admin_commission: Decimal
    distributable_profit: Decimal
    artist_share: Decimal
    producer_share: Decimal

    @property
    def is_distributable(self) -> bool:
        return self.net_profit > ZERO


def calculate_settlement(gross_income: Decimal, approved_expenses: Decimal, terms: SplitTerms) -> SettlementResult:
    """Sof foyda nol yoki manfiy bo'lsa hech kimga ulush hisoblanmaydi.

    Yaxlitlash 1 so'mgacha. Produser ulushi qoldiq sifatida olinadi, shuning uchun
    komissiya + ulushlar har doim sof foydaga aniq teng bo'ladi.
    """
    require_whole(gross_income, "gross_income")
    require_whole(approved_expenses, "approved_expenses")
    if gross_income < ZERO or approved_expenses < ZERO:
        raise InvalidInput("Tushum va xarajat manfiy bo'lishi mumkin emas")

    net_profit = gross_income - approved_expenses
    if net_profit <= ZERO:
        return SettlementResult(gross_income, approved_expenses, net_profit, ZERO, ZERO, ZERO, ZERO)

    commission = round_money(net_profit * terms.admin_percentage / HUNDRED)
    distributable = net_profit - commission
    artist_share = round_money(distributable * terms.artist_percentage / HUNDRED)
    return SettlementResult(
        gross_income=gross_income,
        approved_expenses=approved_expenses,
        net_profit=net_profit,
        admin_commission=commission,
        distributable_profit=distributable,
        artist_share=artist_share,
        producer_share=distributable - artist_share,
    )
