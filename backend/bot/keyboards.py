from collections.abc import Sequence

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from django.conf import settings

from apps.accounts.capabilities import Capability, Role
from apps.accounts.models import User

Rows = list[list[InlineKeyboardButton]]

# (matn, callback, kerakli ruxsat)
_MENUS: dict[str, list[list[tuple[str, str, str | None]]]] = {
    Role.ADMIN: [
        [("📊 Dashboard", "m:dashboard", None)],
        [("🎤 San'atkorlar", "m:artists:0", None), ("🎬 Produserlar", "m:producers:0", None)],
        [
            ("➕ Yangi xizmat", "web:/services/new", Capability.SERVICES_MANAGE),
            ("💵 Daromad kiritish", "f:income", Capability.INCOME_RECORD),
        ],
        [("🧾 Xarajatlar", "m:expenses", None), ("💸 To'lovlar", "m:payments", None)],
        [
            ("📈 Hisobotlar", "m:reports", Capability.REPORTS_VIEW),
            ("⚙️ Sozlamalar", "m:settings", None),
        ],
    ],
    Role.PRODUCER: [
        [("🎤 Mening san'atkorlarim", "m:artists:0", None)],
        [
            ("🎪 Xizmatlar", "m:services:0", None),
            ("➕ Xarajat kiritish", "f:expense", Capability.EXPENSES_SUBMIT),
        ],
        [("💵 Daromadlar", "m:income", None), ("🧾 Xarajatlar", "m:expenses", None)],
        [("💰 Mening ulushim", "m:balance", None), ("💸 To'lovlar", "m:payments", None)],
        [("📈 Hisobotlar", "m:reports", Capability.REPORTS_VIEW)],
    ],
    Role.ARTIST: [
        [("🎪 Mening xizmatlarim", "m:services:0", None)],
        [("💵 Daromadlarim", "m:income", None), ("🧾 Xarajatlar", "m:expenses", None)],
        [("💰 Mening balansim", "m:balance", None), ("💸 To'lovlarim", "m:payments", None)],
        [("📈 Hisobotlar", "m:reports", Capability.REPORTS_VIEW)],
    ],
}


def button(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data)


def web_row(text: str, path: str) -> Rows:
    """Telegram Web App tugmasi faqat https manzilni qabul qiladi."""
    if not settings.WEBAPP_URL.startswith("https://"):
        return []
    return [[InlineKeyboardButton(text=text, web_app=WebAppInfo(url=settings.WEBAPP_URL + path))]]


def markup(rows: Rows, *, home: bool = True) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[*rows, *([[button("🏠 Menyu", "m:home")]] if home else [])])


def main_menu(user: User) -> InlineKeyboardMarkup:
    rows: Rows = web_row("🚀 Ilovani ochish", "/")
    for line in _MENUS[user.role]:
        row: list[InlineKeyboardButton] = []
        for text, data, capability in line:
            if capability and not user.has_capability(capability):
                continue
            if data.startswith("web:"):
                row.extend(item for web in web_row(text, data[4:]) for item in web)
            else:
                row.append(button(text, data))
        if row:
            rows.append(row)
    return markup(rows, home=False)


def pager(prefix: str, page: int, has_next: bool) -> Rows:
    row = []
    if page > 0:
        row.append(button("◀️ Oldingi", f"{prefix}:{page - 1}"))
    if has_next:
        row.append(button("Keyingi ▶️", f"{prefix}:{page + 1}"))
    return [row] if row else []


def choices(prefix: str, items: Sequence[tuple[str, str]], columns: int = 2) -> Rows:
    buttons = [button(label, f"{prefix}:{value}") for value, label in items]
    return [buttons[i : i + columns] for i in range(0, len(buttons), columns)]
