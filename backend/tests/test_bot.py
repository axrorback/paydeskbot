import io
import itertools
from collections import deque
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.methods import AnswerCallbackQuery, EditMessageText, GetFile, SendDocument, SendMessage
from aiogram.types import CallbackQuery, Chat, File, Message, PhotoSize, Update
from aiogram.types import User as TgUser
from asgiref.sync import async_to_sync
from PIL import Image

from apps.accounts.models import User
from apps.accounts.service import UserService
from apps.core.exceptions import InvalidInput
from apps.expenses.models import Expense
from apps.transactions.models import Payment
from bot.amounts import parse_amount
from bot.app import build_dispatcher

pytestmark = pytest.mark.django_db
_ids = itertools.count(1)


class RecordingSession(BaseSession):
    """Telegram o'rniga: so'rovlarni yozib oladi va mos javob qaytaradi."""

    def __init__(self) -> None:
        super().__init__()
        self.requests: deque = deque()
        self.file = b""

    async def make_request(self, bot, method, timeout=None):
        self.requests.append(method)
        if isinstance(method, GetFile):
            return File(file_id=method.file_id, file_unique_id="u", file_path="photo.jpg")
        if isinstance(method, AnswerCallbackQuery):
            return True
        return Message(message_id=next(_ids), date=datetime.now(UTC), chat=Chat(id=1, type="private"))

    async def stream_content(self, url, headers=None, timeout=30, chunk_size=65536, raise_for_status=True):
        yield self.file

    async def close(self) -> None:
        pass


class Phone:
    """Bitta foydalanuvchining bot bilan suhbati."""

    def __init__(self, dispatcher, bot: Bot, telegram_id: int, chat_type: str = "private") -> None:
        self.dispatcher, self.bot = dispatcher, bot
        self.person = TgUser(id=telegram_id, is_bot=False, first_name="T", username="t")
        self.chat = Chat(id=telegram_id, type=chat_type)

    def _feed(self, **event) -> list:
        self.bot.session.requests.clear()
        async_to_sync(self.dispatcher.feed_update)(self.bot, Update(update_id=next(_ids), **event))
        return list(self.bot.session.requests)

    def _message(self, **content) -> Message:
        return Message(
            message_id=next(_ids), date=datetime.now(UTC), chat=self.chat, from_user=self.person, **content
        )

    def say(self, text: str) -> list:
        return self._feed(message=self._message(text=text))

    def send_photo(self) -> list:
        photo = [PhotoSize(file_id="f", file_unique_id="u", width=1, height=1, file_size=100)]
        return self._feed(message=self._message(photo=photo))

    def tap(self, data: str) -> list:
        return self._feed(
            callback_query=CallbackQuery(
                id="1", from_user=self.person, chat_instance="1", data=data, message=self._message(text="x")
            )
        )


def shown(requests: list) -> str:
    return "\n".join(
        r.text or "" for r in requests if isinstance(r, SendMessage | EditMessageText | AnswerCallbackQuery)
    )


def buttons(requests: list) -> list[str]:
    markup = next(r.reply_markup for r in requests if isinstance(r, SendMessage | EditMessageText))
    return [b.callback_data or b.web_app.url for row in markup.inline_keyboard for b in row]


@pytest.fixture(scope="module")
def dispatcher():
    return build_dispatcher(MemoryStorage())


@pytest.fixture
def phone(dispatcher):
    bot = Bot("123456:TEST", session=RecordingSession())
    return lambda user, **extra: Phone(dispatcher, bot, getattr(user, "telegram_id", user), **extra)


def test_start_shows_role_menu_and_web_app(phone, admin, artist, producer):
    expected = {admin: "f:income", producer.user: "f:expense", artist.user: "m:balance"}
    for user, data in expected.items():
        reply = phone(user).say("/start")
        assert user.full_name in shown(reply)
        assert data in buttons(reply)
        assert "https://app.example.uz/" in buttons(reply)
    assert "f:income" not in buttons(phone(artist.user).say("/start"))


def test_unknown_user_gets_no_data(phone, admin):
    stranger = phone(987654)
    assert "ro'yxatdan o'tmagansiz" in shown(stranger.say("/start"))
    assert "ro'yxatdan o'tmagansiz" in shown(stranger.tap("m:dashboard"))


def test_invite_link_registers_user(phone, admin):
    user = UserService.create_admin(admin, full_name="Yangi Admin")
    token = UserService.create_invite(admin, user).split("start=")[1]
    assert "bog'landi" in shown(phone(55501).say(f"/start {token}"))
    assert User.objects.get(pk=user.pk).telegram_id == 55501


def test_group_chats_are_ignored(phone, admin):
    assert phone(admin, chat_type="group").say("/start") == []


def test_every_menu_item_opens(phone, admin, artist, producer, settled):
    for user in (admin, artist.user, producer.user):
        device = phone(user)
        for data in buttons(device.say("/menu")):
            if data.startswith("m:"):
                assert any(isinstance(r, EditMessageText) for r in device.tap(data)), (user.role, data)


def test_role_boundaries_in_callbacks(phone, admin, artist, make_artist, service, settled):
    outsider = phone(make_artist("Begona").user)
    assert "topilmadi" in shown(outsider.tap(f"s:{service.pk}"))
    assert "faqat administrator" in shown(outsider.tap("m:dashboard"))
    assert "ruxsatingiz yo'q" in shown(outsider.tap("exp:no:1"))
    own = shown(phone(artist.user).tap(f"s:{service.pk}"))
    assert "Sizning ulushingiz: 4 320 000 UZS" in own
    assert "2 880 000" not in own


def test_income_flow_saves_once(phone, admin, service):
    device = phone(admin)
    assert f"fs:{service.pk}" in buttons(device.tap("f:income"))
    device.tap(f"fs:{service.pk}")
    assert "tushunmadim" in shown(device.say("besh yuz"))
    device.say("2,5 mln")
    assert "2 500 000 UZS" in shown(device.tap("fm:CASH"))
    assert "saqlandi" in shown(device.tap("f:save"))
    assert "eskirgan" in shown(device.tap("f:save"))
    assert Payment.objects.get(kind="INCOME").amount == Decimal("2500000")


def test_producer_expense_with_receipt_and_admin_approval(phone, admin, producer, service):
    device = phone(producer.user)
    buffer = io.BytesIO()
    Image.new("RGB", (5, 5)).save(buffer, "JPEG")
    device.bot.session.file = buffer.getvalue()
    device.tap("f:expense")
    device.tap(f"fs:{service.pk}")
    device.tap("fc:TRANSPORT")
    device.say("500 ming")
    device.say("Avtobus")
    assert "Chek: bor" in shown(device.send_photo())
    device.tap("f:save")
    expense = Expense.objects.get()
    assert (expense.title, expense.amount, expense.status) == ("Avtobus", Decimal("500000"), "PENDING")
    assert expense.receipt

    assert "Tasdiqlangan" in shown(phone(admin).tap(f"exp:ok:{expense.pk}"))
    assert "allaqachon" in shown(phone(admin).tap(f"exp:ok:{expense.pk}"))


def test_reject_asks_for_reason(phone, admin, producer, service, add_expense):
    expense = add_expense(service, "1000", actor=producer.user, approve=False)
    device = phone(admin)
    assert "nega rad etiladi" in shown(device.tap(f"exp:no:{expense.pk}"))
    device.say("Chek yo'q")
    expense.refresh_from_db()
    assert (expense.status, expense.decision_reason) == ("REJECTED", "Chek yo'q")


def test_report_export_sends_file(phone, artist, settled):
    device = phone(artist.user)
    assert "Hisobot" in shown(device.tap("r:year"))
    for file_format in ("pdf", "xlsx"):
        assert any(isinstance(r, SendDocument) for r in device.tap(f"rx:year:{file_format}"))


def test_login_link(phone, artist):
    assert "https://app.example.uz/login#token=" in shown(phone(artist.user).say("/login"))


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("500000", 500000),
        ("2 000 000", 2000000),
        ("2.000.000", 2000000),
        ("1,500,000 so'm", 1500000),
        ("500 ming", 500000),
        ("1,5 mln", 1500000),
        ("0.25 MLN", 250000),
        ("3mln uzs", 3000000),
    ],
)
def test_parse_amount(text, expected):
    assert parse_amount(text) == Decimal(expected)


@pytest.mark.parametrize("text", ["", "abc", "0", "-5", "1.5", "5 mln 3 ming", "1e9", "١٢", "10 dollar"])
def test_parse_amount_rejects(text):
    with pytest.raises(InvalidInput):
        parse_amount(text)
