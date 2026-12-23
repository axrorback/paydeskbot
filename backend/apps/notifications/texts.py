"""Xabarnoma matnlari. Oddiy matn yuboriladi (parse_mode yo'q), shuning uchun HTML in'eksiya bo'lmaydi."""

from datetime import date
from decimal import Decimal

from apps.core.money import format_uzs

MONTHS = (
    "yanvar",
    "fevral",
    "mart",
    "aprel",
    "may",
    "iyun",
    "iyul",
    "avgust",
    "sentabr",
    "oktabr",
    "noyabr",
    "dekabr",
)


def format_day(value: date) -> str:
    return f"{value.day}-{MONTHS[value.month - 1]}"


def service_confirmed(title: str, event_date: date, amount: Decimal) -> str:
    return f"Yangi xizmat qo'shildi: {title}. Sana: {format_day(event_date)}. Summa: {format_uzs(amount)}."


def service_cancelled(title: str, reason: str) -> str:
    return f"Xizmat bekor qilindi: {title}. Sabab: {reason}"


def expense_submitted(category: str, amount: Decimal, service: str, author: str) -> str:
    return (
        f"Yangi xarajat kiritildi: {category} — {format_uzs(amount)}. Tasdiqlanishi kutilmoqda.\n"
        f"Xizmat: {service}\nKiritdi: {author}"
    )


def expense_reviewed(category: str, amount: Decimal, status: str, reason: str) -> str:
    text = f"Xarajat: {category} — {format_uzs(amount)}. Holati: {status.lower()}."
    return f"{text} Sabab: {reason}" if reason else text


def settlement_approved(title: str, amount: Decimal) -> str:
    return f"Sizning «{title}» xizmati bo'yicha ulushingiz: {format_uzs(amount)}."


def settlement_adjusted(title: str, amount: Decimal, reason: str) -> str:
    return f"«{title}» hisob-kitobiga tuzatish kiritildi. Yangi ulushingiz: {format_uzs(amount)}. Sabab: {reason}"


def settlement_reversed(title: str, reason: str) -> str:
    return f"«{title}» hisob-kitobi bekor qilindi va qayta hisoblanadi. Sabab: {reason}"


def payout_paid(amount: Decimal, title: str, remaining: Decimal) -> str:
    text = f"Hisobingizga {format_uzs(amount)} to'lov qayd etildi ({title})."
    return f"{text} Qoldiq: {format_uzs(remaining)}." if remaining else f"{text} To'liq to'landi."


def payout_cancelled(amount: Decimal, title: str, reason: str) -> str:
    return f"{format_uzs(amount)} to'lov yozuvi bekor qilindi ({title}). Sabab: {reason}"
