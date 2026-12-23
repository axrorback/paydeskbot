import asyncio

from aiogram.fsm.storage.redis import RedisStorage
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from bot.app import build_bot, build_dispatcher, configure

STATE_TTL = 3600


class Command(BaseCommand):
    help = "Telegram botni long polling rejimida ishga tushiradi. Bir vaqtda faqat bitta nusxa ishlashi kerak"

    def handle(self, *args, **options) -> None:
        if not settings.TELEGRAM_BOT_TOKEN:
            raise CommandError("TELEGRAM_BOT_TOKEN berilmagan")
        asyncio.run(self._run())

    @staticmethod
    async def _run() -> None:
        storage = RedisStorage.from_url(settings.REDIS_URL, state_ttl=STATE_TTL, data_ttl=STATE_TTL)
        bot = build_bot()
        dispatcher = build_dispatcher(storage)
        await configure(bot)
        await dispatcher.start_polling(bot, allowed_updates=dispatcher.resolve_used_update_types())
