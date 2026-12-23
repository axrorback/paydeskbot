"""Ko'p bosqichli amallar: daromad va xarajat kiritish, xarajatni tasdiqlash yoki rad etish."""

import io
import uuid
from decimal import Decimal
from typing import Any

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from asgiref.sync import sync_to_async
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.accounts.capabilities import Capability
from apps.accounts.models import User
from apps.core.exceptions import InvalidInput
from apps.core.guards import ensure_can
from apps.core.money import format_uzs
from apps.expenses.models import Expense, ExpenseCategory
from apps.expenses.service import ExpenseService
from apps.services.models import OPEN_STATUSES, Service
from apps.services.selectors import service_scope, visible_services
from apps.transactions.models import PaymentMethod
from apps.transactions.service import PaymentService
from bot import screens
from bot.amounts import parse_amount
from bot.keyboards import button, choices, markup
from bot.ui import show

router = Router(name="flows")

STOP = [button("Bekor qilish", "f:stop")]
CONFIRM = markup([[button("✅ Saqlash", "f:save")], STOP], home=False)


class IncomeFlow(StatesGroup):
    service = State()
    amount = State()
    method = State()
    confirm = State()


class ExpenseFlow(StatesGroup):
    service = State()
    category = State()
    amount = State()
    title = State()
    receipt = State()
    confirm = State()


class RejectFlow(StatesGroup):
    reason = State()


def _get_service(user: User, service_id: int) -> Service:
    service = visible_services(user).filter(pk=service_id, status__in=OPEN_STATUSES).first()
    if service is None:
        raise InvalidInput("Xizmat topilmadi yoki yopilgan")
    return service


def _get_expense(user: User, expense_id: int) -> Expense:
    expense = Expense.objects.filter(service_scope(user, "service__"), pk=expense_id).first()
    if expense is None:
        raise InvalidInput("Xarajat topilmadi")
    return expense


# --- Umumiy boshlanish --------------------------------------------------------------------


@router.callback_query(F.data == "f:stop")
async def stop(query: CallbackQuery, user: User, state: FSMContext) -> None:
    await state.clear()
    await show(query, await sync_to_async(screens.home)(user))


@router.callback_query(F.data.in_({"f:income", "f:expense"}))
async def begin(query: CallbackQuery, user: User, state: FSMContext) -> None:
    is_income = query.data == "f:income"
    ensure_can(user, Capability.INCOME_RECORD if is_income else Capability.EXPENSES_SUBMIT)
    screen = await sync_to_async(screens.pick_service)(user, OPEN_STATUSES)
    if screen is None:
        await query.answer("Tasdiqlangan ochiq xizmat yo'q", show_alert=True)
        return
    await state.clear()
    await state.set_state(IncomeFlow.service if is_income else ExpenseFlow.service)
    # Kalit oqim boshida beriladi: "Saqlash" ikki marta bosilsa ham bitta yozuv bo'ladi.
    await state.update_data(key=uuid.uuid4().hex)
    await show(query, screen)


@router.callback_query(IncomeFlow.service, F.data.regexp(r"^fs:\d+$"))
@router.callback_query(ExpenseFlow.service, F.data.regexp(r"^fs:\d+$"))
async def choose_service(query: CallbackQuery, user: User, state: FSMContext) -> None:
    service = await sync_to_async(_get_service)(user, int(query.data.split(":")[1]))
    await state.update_data(service=service.pk, title=service.title)
    if await state.get_state() == IncomeFlow.service.state:
        await state.set_state(IncomeFlow.amount)
        await show(query, (f"{service.title}\n\nTushgan summani yozing:", markup([STOP], home=False)))
    else:
        await state.set_state(ExpenseFlow.category)
        rows = [*choices("fc", ExpenseCategory.choices), STOP]
        await show(query, (f"{service.title}\n\nXarajat kategoriyasi:", markup(rows, home=False)))


# --- Daromad ------------------------------------------------------------------------------


@router.message(IncomeFlow.amount, F.text)
async def income_amount(message: Message, state: FSMContext) -> None:
    amount = parse_amount(message.text)
    await state.update_data(amount=str(amount))
    await state.set_state(IncomeFlow.method)
    rows = [*choices("fm", PaymentMethod.choices), STOP]
    await message.answer(f"{format_uzs(amount)}\n\nTo'lov usuli:", reply_markup=markup(rows, home=False))


@router.callback_query(IncomeFlow.method, F.data.startswith("fm:"))
async def income_method(query: CallbackQuery, state: FSMContext) -> None:
    method = PaymentMethod(query.data.split(":")[1])
    data = await state.update_data(method=method.value)
    await state.set_state(IncomeFlow.confirm)
    text = (
        "Tushumni tekshiring:\n\n"
        f"Xizmat: {data['title']}\nSumma: {format_uzs(Decimal(data['amount']))}\nUsul: {method.label}\nSana: bugun"
    )
    await show(query, (text, CONFIRM))


def _save_income(user: User, data: dict[str, Any]) -> None:
    PaymentService.record_income(
        user,
        _get_service(user, data["service"]),
        idempotency_key=data["key"],
        amount=Decimal(data["amount"]),
        method=data["method"],
        paid_on=timezone.localdate(),
    )


@router.callback_query(IncomeFlow.confirm, F.data == "f:save")
async def income_save(query: CallbackQuery, user: User, state: FSMContext) -> None:
    data = await state.get_data()
    await sync_to_async(_save_income)(user, data)
    await state.clear()
    text = f"✅ Tushum saqlandi: {format_uzs(Decimal(data['amount']))}\nXizmat: {data['title']}"
    await show(query, (text, markup([[button("➕ Yana kiritish", "f:income")]])))


# --- Xarajat ------------------------------------------------------------------------------


@router.callback_query(ExpenseFlow.category, F.data.startswith("fc:"))
async def expense_category(query: CallbackQuery, state: FSMContext) -> None:
    category = ExpenseCategory(query.data.split(":")[1])
    await state.update_data(category=category.value)
    await state.set_state(ExpenseFlow.amount)
    await show(query, (f"{category.label}\n\nSummani yozing:", markup([STOP], home=False)))


@router.message(ExpenseFlow.amount, F.text)
async def expense_amount(message: Message, state: FSMContext) -> None:
    await state.update_data(amount=str(parse_amount(message.text)))
    await state.set_state(ExpenseFlow.title)
    await message.answer(
        "Nima uchun sarflandi? Qisqacha yozing:",
        reply_markup=markup([[button("O'tkazib yuborish", "f:skip")], STOP], home=False),
    )


@router.message(ExpenseFlow.title, F.text)
async def expense_title(message: Message, state: FSMContext) -> None:
    await state.update_data(name=message.text.strip()[:150])
    await _ask_receipt(message, state)


@router.callback_query(ExpenseFlow.title, F.data == "f:skip")
async def expense_title_skip(query: CallbackQuery, state: FSMContext) -> None:
    await _ask_receipt(query, state)


async def _ask_receipt(event: CallbackQuery | Message, state: FSMContext) -> None:
    await state.set_state(ExpenseFlow.receipt)
    keyboard = markup([[button("Cheksiz davom etish", "f:skip")], STOP], home=False)
    await show(event, ("Chek rasmini yoki PDF faylini yuboring:", keyboard))


@router.message(ExpenseFlow.receipt, F.photo | F.document)
async def expense_receipt(message: Message, state: FSMContext) -> None:
    file = message.photo[-1] if message.photo else message.document
    if (file.file_size or 0) > settings.MAX_UPLOAD_BYTES:
        raise InvalidInput("Fayl juda katta")
    await state.update_data(file_id=file.file_id)
    await _ask_expense_confirm(message, state)


@router.callback_query(ExpenseFlow.receipt, F.data == "f:skip")
async def expense_receipt_skip(query: CallbackQuery, state: FSMContext) -> None:
    await _ask_expense_confirm(query, state)


async def _ask_expense_confirm(event: CallbackQuery | Message, state: FSMContext) -> None:
    data = await state.get_data()
    await state.set_state(ExpenseFlow.confirm)
    category = ExpenseCategory(data["category"]).label
    text = (
        "Xarajatni tekshiring:\n\n"
        f"Xizmat: {data['title']}\nKategoriya: {category}\nNomi: {data.get('name', category)}\n"
        f"Summa: {format_uzs(Decimal(data['amount']))}\nChek: {'bor' if 'file_id' in data else "yo'q"}"
    )
    await show(event, (text, CONFIRM))


def _save_expense(user: User, data: dict[str, Any], receipt: bytes | None) -> None:
    ExpenseService.submit(
        user,
        _get_service(user, data["service"]),
        idempotency_key=data["key"],
        title=data.get("name") or ExpenseCategory(data["category"]).label,
        category=data["category"],
        amount=Decimal(data["amount"]),
        spent_on=timezone.localdate(),
        receipt=SimpleUploadedFile("receipt", receipt) if receipt else None,
    )


@router.callback_query(ExpenseFlow.confirm, F.data == "f:save")
async def expense_save(query: CallbackQuery, user: User, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    receipt = None
    if "file_id" in data:
        buffer = await bot.download(data["file_id"], destination=io.BytesIO())
        receipt = buffer.getvalue()
    await sync_to_async(_save_expense)(user, data, receipt)
    await state.clear()
    text = f"✅ Xarajat yuborildi: {format_uzs(Decimal(data['amount']))}\nTasdiqlanishi kutilmoqda."
    await show(query, (text, markup([[button("➕ Yana kiritish", "f:expense")]])))


# --- Tasdiqlash ---------------------------------------------------------------------------


@router.callback_query(F.data.regexp(r"^exp:ok:\d+$"))
async def approve_expense(query: CallbackQuery, user: User) -> None:
    def approve() -> screens.Screen:
        expense = ExpenseService.approve(user, _get_expense(user, int(query.data.split(":")[2])))
        return screens.expense_detail(user, expense.pk)

    await show(query, await sync_to_async(approve)())


@router.callback_query(F.data.regexp(r"^exp:no:\d+$"))
async def ask_reject_reason(query: CallbackQuery, user: User, state: FSMContext) -> None:
    ensure_can(user, Capability.EXPENSES_APPROVE)
    expense = await sync_to_async(_get_expense)(user, int(query.data.split(":")[2]))
    await state.clear()
    await state.set_state(RejectFlow.reason)
    await state.update_data(expense=expense.pk)
    text = f"«{expense.title}» ({format_uzs(expense.amount)}) nega rad etiladi? Sababini yozing:"
    await show(query, (text, markup([STOP], home=False)))


@router.message(RejectFlow.reason, F.text)
async def reject_expense(message: Message, user: User, state: FSMContext) -> None:
    expense_id = (await state.get_data())["expense"]

    def reject() -> screens.Screen:
        ExpenseService.reject(user, _get_expense(user, expense_id), message.text)
        return screens.expense_detail(user, expense_id)

    screen = await sync_to_async(reject)()
    await state.clear()
    await show(message, screen)


# --- Boshqa xabarlar ----------------------------------------------------------------------


@router.callback_query()
async def stale_button(query: CallbackQuery) -> None:
    await query.answer("Bu tugma eskirgan. /menu ni bosing", show_alert=True)


@router.message()
async def fallback(message: Message, user: User, state: FSMContext) -> None:
    if await state.get_state():
        await message.answer("Bu bosqichda boshqa turdagi javob kerak. Bekor qilish uchun /cancel.")
        return
    await show(message, await sync_to_async(screens.home)(user))
