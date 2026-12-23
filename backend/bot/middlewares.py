import asyncio
import logging
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware, Bot
from aiogram.client.session.middlewares.base import BaseRequestMiddleware, NextRequestMiddlewareType
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramNetworkError, TelegramRetryAfter, TelegramServerError
from aiogram.methods import Response, TelegramMethod
from aiogram.types import CallbackQuery, Message, TelegramObject
from asgiref.sync import sync_to_async
from django.core.cache import cache
from django.db import close_old_connections

from apps.accounts.models import User
from apps.core.context import RequestContext, reset_context, set_context
from apps.core.exceptions import DomainError

logger = logging.getLogger(__name__)

Handler = Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]]
FLOOD_LIMIT = 30
FLOOD_WINDOW = 10
MAX_RETRIES = 3
MAX_WAIT = 30


def _is_flooding(telegram_id: int) -> bool:
    key = f"bot:flood:{telegram_id}"
    cache.add(key, 0, FLOOD_WINDOW)
    try:
        return cache.incr(key) > FLOOD_LIMIT
    except ValueError:
        return False


@sync_to_async
def _load_user(telegram_id: int) -> tuple[bool, User | None]:
    close_old_connections()
    if _is_flooding(telegram_id):
        return True, None
    return False, User.objects.filter(telegram_id=telegram_id, is_active=True).first()


async def _reply(event: TelegramObject, text: str) -> None:
    if isinstance(event, CallbackQuery):
        await event.answer(text[:200], show_alert=True)
    elif isinstance(event, Message):
        await event.answer(text)


class AccessMiddleware(BaseMiddleware):
    """Foydalanuvchini Telegram ID bo'yicha aniqlaydi va biznes xatolarini chatga chiqaradi.

    Moliyaviy ma'lumot guruhda ko'rinib qolmasligi uchun faqat shaxsiy chat bilan ishlaydi.
    """

    async def __call__(self, handler: Handler, event: TelegramObject, data: dict[str, Any]) -> Any:
        message = event.message if isinstance(event, CallbackQuery) else event
        if message is None or message.chat.type != ChatType.PRIVATE or event.from_user is None:
            return None
        flooding, user = await _load_user(event.from_user.id)
        if flooding:
            return None

        is_start = isinstance(event, Message) and (event.text or "").startswith("/start")
        if user is None and not is_start:
            await _reply(event, "Siz ro'yxatdan o'tmagansiz. Administratordan taklif havolasini so'rang.")
            return None

        data["user"] = user
        token = set_context(RequestContext(request_id=uuid.uuid4().hex[:16], channel="bot"))
        try:
            return await handler(event, data)
        except DomainError as exc:
            await _reply(event, exc.message)
        except Exception:
            logger.exception("Bot xatosi")
            await _reply(event, "Kutilmagan xatolik. Birozdan keyin qayta urinib ko'ring.")
        finally:
            reset_context(token)
        return None


class RetryMiddleware(BaseRequestMiddleware):
    """Telegram limiti va vaqtinchalik uzilishlarda so'rovni qayta yuboradi."""

    async def __call__(
        self, make_request: NextRequestMiddlewareType, bot: Bot, method: TelegramMethod
    ) -> Response:
        for attempt in range(MAX_RETRIES):
            try:
                return await make_request(bot, method)
            except TelegramRetryAfter as exc:
                if exc.retry_after > MAX_WAIT:
                    raise
                await asyncio.sleep(exc.retry_after)
            except (TelegramNetworkError, TelegramServerError):
                await asyncio.sleep(2**attempt)
        return await make_request(bot, method)
