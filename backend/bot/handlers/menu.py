from aiogram import F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import BufferedInputFile, CallbackQuery, Message
from asgiref.sync import sync_to_async

from apps.accounts.models import User
from apps.accounts.service import UserService
from bot import screens
from bot.ui import show

router = Router(name="menu")

# Callback nomi -> (ekran, sahifalanadimi)
SCREENS = {
    "home": (screens.home, False),
    "dashboard": (screens.dashboard, False),
    "artists": (screens.artists, True),
    "producers": (screens.producers, True),
    "services": (screens.services, True),
    "income": (screens.income, False),
    "expenses": (screens.expenses, False),
    "balance": (screens.balance, False),
    "payments": (screens.payments, False),
    "reports": (screens.reports, False),
    "settings": (screens.settings_screen, False),
}
DETAILS = {"a": screens.artist_detail, "s": screens.service_detail, "x": screens.expense_detail}


@router.message(CommandStart())
async def start(message: Message, command: CommandObject, user: User | None, state: FSMContext) -> None:
    await state.clear()
    payload = command.args or ""
    if user is None and payload.startswith("inv_"):
        user = await sync_to_async(UserService.accept_invite)(
            payload.removeprefix("inv_"), message.from_user.id, message.from_user.username or ""
        )
        await message.answer("Telegram hisobingiz platformaga bog'landi.")
    if user is None:
        await message.answer(
            "Bu PayDeskBot, san'atkorlar uchun hisob-kitob platformasi.\n\n"
            "Siz hali ro'yxatdan o'tmagansiz. Administratordan taklif havolasini so'rang.\n"
            f"Telegram ID: {message.from_user.id}"
        )
        return
    await show(message, await sync_to_async(screens.home)(user))


@router.message(Command("menu"))
async def menu(message: Message, user: User, state: FSMContext) -> None:
    await state.clear()
    await show(message, await sync_to_async(screens.home)(user))


@router.message(Command("cancel"))
async def cancel(message: Message, user: User, state: FSMContext) -> None:
    await state.clear()
    text, keyboard = await sync_to_async(screens.home)(user)
    await message.answer("Bekor qilindi.\n\n" + text, reply_markup=keyboard)


@router.message(Command("login"))
async def login(message: Message, user: User) -> None:
    url = await sync_to_async(UserService.web_login_url)(user)
    await message.answer(
        f"Kompyuter brauzerida ochish uchun havola (3 daqiqa, bir marta ishlaydi):\n{url}\n\n"
        "Uni hech kimga yubormang.",
        disable_web_page_preview=True,
        protect_content=True,
    )


@router.callback_query(F.data.startswith("m:"))
async def open_screen(query: CallbackQuery, user: User, state: FSMContext) -> None:
    await state.clear()
    _, name, *rest = query.data.split(":")
    screen, paged = SCREENS[name]
    args = (int(rest[0]),) if paged else ()
    await show(query, await sync_to_async(screen)(user, *args))


@router.callback_query(F.data.regexp(r"^[asx]:\d+$"))
async def open_detail(query: CallbackQuery, user: User) -> None:
    kind, object_id = query.data.split(":")
    await show(query, await sync_to_async(DETAILS[kind])(user, int(object_id)))


@router.callback_query(F.data.startswith("r:"))
async def open_report(query: CallbackQuery, user: User) -> None:
    await show(query, await sync_to_async(screens.report)(user, query.data.split(":")[1]))


@router.callback_query(F.data.regexp(r"^rx:\w+:(pdf|xlsx)$"))
async def export_report(query: CallbackQuery, user: User) -> None:
    _, period, file_format = query.data.split(":")
    name, content = await sync_to_async(screens.report_file)(user, period, file_format)
    await query.message.answer_document(BufferedInputFile(content, filename=name))
    await query.answer()
