"""Bot ekranlari: foydalanuvchi va parametrdan matn hamda klaviatura yasaydi.

Funksiyalar sinxron, ma'lumotni faqat rolga mos selektorlardan oladi.
"""

from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

from aiogram.types import InlineKeyboardMarkup
from django.utils import timezone

from apps.accounts.capabilities import Capability
from apps.accounts.models import User
from apps.artists.selectors import visible_artists
from apps.core.exceptions import AccessDenied, InvalidInput
from apps.core.guards import ensure_can
from apps.core.money import format_uzs
from apps.expenses.models import Expense, ExpenseStatus
from apps.finance.balances import visible_shares, with_producer_balance
from apps.finance.service import FinanceSettingsService
from apps.notifications.texts import format_day
from apps.producers.models import Producer
from apps.reports.exports import render_pdf, render_xlsx
from apps.reports.service import ReportFilter, ReportService
from apps.services.models import Service
from apps.services.selectors import service_scope, visible_services, with_totals
from apps.settlements.models import ShareStatus
from apps.transactions.models import Bucket, PaymentKind, PaymentStatus
from apps.transactions.selectors import visible_payments, visible_transactions
from bot.keyboards import Rows, button, choices, main_menu, markup, pager, web_row

Screen = tuple[str, InlineKeyboardMarkup]
PAGE = 8
PERIODS = [("today", "Bugun"), ("week", "Shu hafta"), ("month", "Shu oy"), ("year", "Shu yil")]


def home(user: User) -> Screen:
    return (
        f"Assalomu alaykum, {user.full_name}!\nRolingiz: {user.get_role_display()}.\n\nKerakli bo'limni tanlang.",
        main_menu(user),
    )


def _admin_only(user: User) -> None:
    if not user.is_admin:
        raise AccessDenied("Bu bo'lim faqat administrator uchun")


def dashboard(user: User) -> Screen:
    _admin_only(user)
    data = ReportService(user).dashboard()
    totals = data["totals"]
    lines = [
        "📊 Dashboard",
        "",
        f"Bugungi tushum: {format_uzs(data['today_income'])}",
        f"Shu oy tushumi: {format_uzs(data['month_income'])}",
        "",
        f"Umumiy tushum: {format_uzs(totals['gross_income'])}",
        f"Xarajatlar: {format_uzs(totals['approved_expenses'])}",
        f"Sof foyda: {format_uzs(totals['net_profit'])}",
        f"Komissiya: {format_uzs(totals['admin_commission'])}",
        f"San'atkorlar ulushi: {format_uzs(totals['artist_total'])}",
        f"Produserlar ulushi: {format_uzs(totals['producer_total'])}",
        f"To'lanmagan: {format_uzs(totals['outstanding'])}",
        "",
        f"Kutilayotgan xarajatlar: {data['pending_expenses']} ta",
        f"Hisob-kitob kutmoqda: {data['awaiting_settlement']} ta",
    ]
    return "\n".join(lines), markup(web_row("Batafsil", "/"))


def artists(user: User, page: int) -> Screen:
    if user.is_artist:
        raise AccessDenied("Bu bo'lim siz uchun emas")
    rows = list(visible_artists(user)[page * PAGE : (page + 1) * PAGE + 1])
    if not rows:
        return "🎤 San'atkorlar hali qo'shilmagan.", markup(web_row("Ilovada ochish", "/artists"))
    items = [(str(artist.pk), artist.user.full_name) for artist in rows[:PAGE]]
    keyboard = choices("a", items) + pager("m:artists", page, len(rows) > PAGE)
    return "🎤 San'atkorlar. Batafsil ko'rish uchun tanlang.", markup(keyboard)


def artist_detail(user: User, artist_id: int) -> Screen:
    artist = visible_artists(user).filter(pk=artist_id).first()
    if artist is None:
        raise InvalidInput("San'atkor topilmadi")
    lines = [
        f"🎤 {artist.user.full_name}",
        f"Telefon: {artist.user.phone or 'kiritilmagan'}",
        f"Produser: {artist.producer or 'biriktirilmagan'}",
        "",
        f"Tushum: {format_uzs(artist.gross_income)}",
        f"Xarajat: {format_uzs(artist.approved_expenses)}",
        f"Sof foyda: {format_uzs(artist.net_profit)}",
    ]
    if user.is_admin:
        lines += [
            f"Hisoblangan ulush: {format_uzs(artist.earned)}",
            f"To'langan: {format_uzs(artist.paid)}",
            f"Kutilayotgan: {format_uzs(artist.outstanding)}",
        ]
    rows = [*web_row("Ilovada ochish", f"/artists/{artist.pk}"), [button("◀️ Ro'yxat", "m:artists:0")]]
    return "\n".join(lines), markup(rows)


def producers(user: User, page: int) -> Screen:
    _admin_only(user)
    queryset = with_producer_balance(Producer.objects.select_related("user"), user).order_by(
        "user__full_name", "id"
    )
    rows = list(queryset[page * PAGE : (page + 1) * PAGE + 1])
    if not rows:
        return "🎬 Produserlar hali qo'shilmagan.", markup(web_row("Ilovada ochish", "/producers"))
    lines = ["🎬 Produserlar", ""]
    lines += [f"{p.user.full_name}\n  Kutilayotgan: {format_uzs(p.outstanding)}" for p in rows[:PAGE]]
    keyboard = pager("m:producers", page, len(rows) > PAGE) + web_row("Ilovada ochish", "/producers")
    return "\n".join(lines), markup(keyboard)


def services(user: User, page: int) -> Screen:
    rows = list(visible_services(user)[page * PAGE : (page + 1) * PAGE + 1])
    if not rows:
        return "🎪 Hozircha xizmatlar yo'q.", markup([])
    items = [(str(s.pk), f"{format_day(s.event_date)} · {s.title}"[:60]) for s in rows[:PAGE]]
    keyboard = choices("s", items, columns=1) + pager("m:services", page, len(rows) > PAGE)
    return "🎪 Xizmatlar. Batafsil ko'rish uchun tanlang.", markup(keyboard)


def service_detail(user: User, service_id: int) -> Screen:
    service = with_totals(visible_services(user)).filter(pk=service_id).first()
    if service is None:
        raise InvalidInput("Xizmat topilmadi")
    lines = [
        f"🎪 {service.title}",
        f"{service.get_service_type_display()}, {format_day(service.event_date)} {service.event_date.year}",
        f"San'atkor: {service.artist}",
        f"Holati: {service.get_status_display()}",
        "",
        f"Kelishilgan: {format_uzs(service.agreed_amount)}",
        f"Tushgan: {format_uzs(service.received_amount)}",
        f"Xarajat: {format_uzs(service.expense_amount)}",
        f"Sof foyda: {format_uzs(service.received_amount - service.expense_amount)}",
    ]
    shares = visible_shares(user).filter(settlement__service=service).exclude(status=ShareStatus.CANCELLED)
    for share in shares:
        owner = f"{share.recipient.full_name} ulushi" if user.is_admin else "Sizning ulushingiz"
        lines.append(f"{owner}: {format_uzs(share.amount)}, qoldiq {format_uzs(share.remaining)}")
    rows = [*web_row("Ilovada ochish", f"/services/{service.pk}"), [button("◀️ Ro'yxat", "m:services:0")]]
    return "\n".join(lines), markup(rows)


def income(user: User) -> Screen:
    totals = ReportService(user).dashboard()
    lines = [
        "💵 Daromadlar",
        "",
        f"Shu oy: {format_uzs(totals['month_income'])}",
        f"Jami: {format_uzs(totals['totals']['gross_income'])}",
        f"Sof foyda: {format_uzs(totals['totals']['net_profit'])}",
        "",
    ]
    entries = visible_transactions(user).filter(bucket=Bucket.INCOME)[:PAGE]
    lines += [f"{format_day(t.occurred_on)} · {t.service.title}: {format_uzs(t.amount)}" for t in entries]
    if not entries:
        lines.append("Hali tushum qayd etilmagan.")
    return "\n".join(lines), markup(web_row("Batafsil", "/finance"))


def expenses(user: User) -> Screen:
    queryset = Expense.objects.filter(service_scope(user, "service__")).select_related("service")
    if user.is_admin:
        pending = list(queryset.filter(status=ExpenseStatus.PENDING).order_by("id")[: PAGE + 1])
        keyboard = [
            [button(f"{e.get_category_display()} · {format_uzs(e.amount)} · {e.service.title}"[:60], f"x:{e.pk}")]
            for e in pending[:PAGE]
        ]
        if user.has_capability(Capability.EXPENSES_SUBMIT):
            keyboard.append([button("➕ Xarajat kiritish", "f:expense")])
        text = "🧾 Tasdiqlanishi kutilayotgan xarajatlar" if pending else "🧾 Kutilayotgan xarajat yo'q."
        return text, markup(keyboard + web_row("Barcha xarajatlar", "/expenses"))
    if user.is_artist:
        queryset = queryset.filter(status=ExpenseStatus.APPROVED)
    rows = list(queryset[:PAGE])
    lines = ["🧾 So'nggi xarajatlar", ""] + [
        f"{format_day(e.spent_on)} · {e.title}: {format_uzs(e.amount)} ({e.get_status_display().lower()})"
        for e in rows
    ]
    if not rows:
        lines.append("Xarajatlar yo'q.")
    return "\n".join(lines), markup(web_row("Batafsil", "/expenses"))


def expense_detail(user: User, expense_id: int) -> Screen:
    ensure_can(user, Capability.EXPENSES_APPROVE)
    expense = (
        Expense.objects.select_related("service", "submitted_by")
        .filter(service_scope(user, "service__"), pk=expense_id)
        .first()
    )
    if expense is None:
        raise InvalidInput("Xarajat topilmadi")
    lines = [
        f"🧾 {expense.title}",
        f"Kategoriya: {expense.get_category_display()}",
        f"Summa: {format_uzs(expense.amount)}",
        f"Xizmat: {expense.service.title}",
        f"Kiritdi: {expense.submitted_by.full_name}",
        f"Sana: {format_day(expense.spent_on)}",
        "Chek: " + ("bor (ilovada ochiladi)" if expense.receipt else "yo'q"),
        f"Holati: {expense.get_status_display()}",
    ]
    if expense.note:
        lines.insert(-1, f"Izoh: {expense.note}")
    rows: Rows = []
    if expense.status == ExpenseStatus.PENDING:
        rows.append(
            [button("✅ Tasdiqlash", f"exp:ok:{expense.pk}"), button("❌ Rad etish", f"exp:no:{expense.pk}")]
        )
    rows += [*web_row("Ilovada ochish", f"/services/{expense.service_id}"), [button("◀️ Ro'yxat", "m:expenses")]]
    return "\n".join(lines), markup(rows)


def balance(user: User) -> Screen:
    if user.is_admin:
        raise AccessDenied("Bu bo'lim san'atkor va produserlar uchun")
    totals = ReportService(user).dashboard()["totals"]
    lines = [
        "💰 Balans",
        "",
        f"Hisoblangan ulush: {format_uzs(totals['earned'])}",
        f"To'langan: {format_uzs(totals['paid'])}",
        f"Kutilayotgan: {format_uzs(totals['outstanding'])}",
    ]
    unpaid = visible_shares(user).filter(status__in=[ShareStatus.PENDING, ShareStatus.PARTIAL])[:PAGE]
    if unpaid:
        lines += ["", "To'lanishi kutilmoqda:"]
        lines += [f"{s.settlement.service.title}: {format_uzs(s.remaining)}" for s in unpaid]
    return "\n".join(lines), markup(web_row("Batafsil", "/finance"))


def payments(user: User) -> Screen:
    if user.is_admin:
        shares = list(
            visible_shares(user)
            .filter(status__in=[ShareStatus.PENDING, ShareStatus.PARTIAL])
            .order_by("created_at")[: PAGE + 1]
        )
        if not shares:
            return "💸 To'lanmagan ulush yo'q.", markup([])
        lines = ["💸 To'lanishi kerak bo'lgan ulushlar", ""]
        lines += [
            f"{s.recipient.full_name} · {s.settlement.service.title}\n  Qoldiq: {format_uzs(s.remaining)}"
            for s in shares[:PAGE]
        ]
        # To'lov faqat ilovada: u yerda administrator ikkinchi bosqichdan o'tadi.
        return "\n".join(lines), markup(web_row("To'lov qilish", "/finance"))
    rows = visible_payments(user).filter(kind=PaymentKind.PAYOUT, status=PaymentStatus.PAID)[:PAGE]
    lines = ["💸 Olingan to'lovlar", ""]
    lines += [f"{format_day(p.paid_on)} · {p.service.title}: {format_uzs(p.amount)}" for p in rows]
    if not rows:
        lines.append("Hali to'lov qayd etilmagan.")
    return "\n".join(lines), markup(web_row("Batafsil", "/finance"))


def settings_screen(user: User) -> Screen:
    _admin_only(user)
    config = FinanceSettingsService.get()
    text = (
        "⚙️ Standart kelishuv\n\n"
        f"Administrator komissiyasi: {config.admin_percentage}%\n"
        f"San'atkor: {config.artist_percentage}%\n"
        f"Produser: {config.producer_percentage}%\n\n"
        "O'zgartirish ilovada amalga oshiriladi."
    )
    return text, markup(web_row("Sozlamalarni ochish", "/settings"))


def reports(user: User) -> Screen:
    ensure_can(user, Capability.REPORTS_VIEW)
    return "📈 Qaysi davr uchun hisobot kerak?", markup(choices("r", PERIODS))


def _report_filter(period: str) -> ReportFilter:
    today = timezone.localdate()
    starts: dict[str, Callable[[date], date]] = {
        "today": lambda d: d,
        "week": lambda d: d - timedelta(days=d.weekday()),
        "month": lambda d: d.replace(day=1),
        "year": lambda d: d.replace(month=1, day=1),
    }
    if period not in starts:
        raise InvalidInput("Noma'lum davr")
    return ReportFilter(starts[period](today), today, granularity="month" if period == "year" else "day")


def report(user: User, period: str) -> Screen:
    ensure_can(user, Capability.REPORTS_VIEW)
    data = ReportService(user).build(_report_filter(period))
    summary: dict[str, Any] = data["summary"]
    lines = [
        f"📈 Hisobot: {dict(PERIODS)[period].lower()}",
        "",
        f"Tushum: {format_uzs(summary['gross_income'])}",
        f"Xarajat: {format_uzs(summary['approved_expenses'])}",
        f"Sof foyda: {format_uzs(summary['net_profit'])}",
    ]
    if user.is_admin:
        lines.append(f"Komissiya: {format_uzs(summary['admin_commission'])}")
    else:
        lines.append(f"Hisoblangan ulush: {format_uzs(summary['earned'])}")
    lines.append(f"Tadbirlar: {data['services']['total']} ta")
    rows: Rows = []
    if user.has_capability(Capability.REPORTS_EXPORT):
        rows.append([button("📄 PDF", f"rx:{period}:pdf"), button("📗 Excel", f"rx:{period}:xlsx")])
    rows.append([button("◀️ Boshqa davr", "m:reports")])
    return "\n".join(lines), markup(rows)


def report_file(user: User, period: str, file_format: str) -> tuple[str, bytes]:
    ensure_can(user, Capability.REPORTS_VIEW)
    ensure_can(user, Capability.REPORTS_EXPORT)
    filters = _report_filter(period)
    render = {"pdf": render_pdf, "xlsx": render_xlsx}[file_format]
    content = render(ReportService(user).build(filters), user.full_name)
    return f"paydesk-{filters.date_from}-{filters.date_to}.{file_format}", content


def pick_service(user: User, statuses: frozenset[str]) -> tuple[str, InlineKeyboardMarkup] | None:
    """Oqim boshida xizmat tanlash. Sanasi eng yaqinlari birinchi turadi."""
    rows: list[Service] = list(visible_services(user).filter(status__in=statuses)[:10])
    if not rows:
        return None
    items = [(str(s.pk), f"{format_day(s.event_date)} · {s.title}"[:60]) for s in rows]
    return "Xizmatni tanlang:", markup(
        [*choices("fs", items, columns=1), [button("Bekor qilish", "f:stop")]], home=False
    )
