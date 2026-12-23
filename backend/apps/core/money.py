"""Pul bilan ishlash qoidalari: faqat Decimal, eng kichik birlik 1 so'm (tiyin muomalada yo'q)."""

from decimal import ROUND_HALF_UP, Decimal

from django.db import models

from apps.core.exceptions import InvalidInput

ZERO = Decimal("0")
HUNDRED = Decimal("100")
MONEY_QUANTUM = Decimal("1")
MAX_AMOUNT = Decimal("999999999999")


class MoneyField(models.DecimalField):
    def __init__(self, *args, **kwargs) -> None:
        kwargs.setdefault("max_digits", 18)
        kwargs.setdefault("decimal_places", 2)
        super().__init__(*args, **kwargs)


class PercentField(models.DecimalField):
    def __init__(self, *args, **kwargs) -> None:
        kwargs.setdefault("max_digits", 5)
        kwargs.setdefault("decimal_places", 2)
        super().__init__(*args, **kwargs)


def round_money(value: Decimal) -> Decimal:
    return value.quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)


def require_whole(value: Decimal, field: str = "amount") -> Decimal:
    if not isinstance(value, Decimal) or not value.is_finite():
        raise InvalidInput("Summa Decimal turida bo'lishi kerak", field=field)
    if value != value.to_integral_value():
        raise InvalidInput("Summa butun so'mda kiritiladi", field=field)
    if abs(value) > MAX_AMOUNT:
        raise InvalidInput("Summa juda katta", field=field)
    return value


def require_positive(value: Decimal, field: str = "amount") -> Decimal:
    require_whole(value, field)
    if value <= ZERO:
        raise InvalidInput("Summa noldan katta bo'lishi kerak", field=field)
    return value


def require_percent(value: Decimal, field: str) -> Decimal:
    if not isinstance(value, Decimal) or not value.is_finite() or not ZERO <= value <= HUNDRED:
        raise InvalidInput("Foiz 0 dan 100 gacha bo'lishi kerak", field=field)
    if value != value.quantize(Decimal("0.01")):
        raise InvalidInput("Foizda ko'pi bilan 2 ta kasr xona bo'ladi", field=field)
    return value


def format_uzs(value: Decimal) -> str:
    return f"{round_money(value):,}".replace(",", " ") + " UZS"
