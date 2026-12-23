from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.fsm.storage.base import BaseStorage
from aiogram.types import BotCommand, BotCommandScopeAllPrivateChats, MenuButtonWebApp, WebAppInfo
from django.conf import settings

from bot.handlers import flows, menu
from bot.middlewares import AccessMiddleware, RetryMiddleware

COMMANDS = [
    BotCommand(command="menu", description="Asosiy menyu"),
    BotCommand(command="login", description="Kompyuter brauzerida ochish"),
    BotCommand(command="cancel", description="Joriy amalni bekor qilish"),
]


def build_dispatcher(storage: BaseStorage) -> Dispatcher:
    dispatcher = Dispatcher(storage=storage)
    access = AccessMiddleware()
    dispatcher.message.outer_middleware(access)
    dispatcher.callback_query.outer_middleware(access)
    for module_router in (menu.router, flows.router):
        dispatcher.include_router(module_router)
    return dispatcher


def build_bot() -> Bot:
    session = AiohttpSession(api=TelegramAPIServer.from_base(settings.TELEGRAM_API_BASE))
    session.middleware(RetryMiddleware())
    return Bot(settings.TELEGRAM_BOT_TOKEN, session=session)


async def configure(bot: Bot) -> None:
    await bot.delete_webhook()
    await bot.set_my_commands(COMMANDS, scope=BotCommandScopeAllPrivateChats())
    if settings.WEBAPP_URL.startswith("https://"):
        web_app = WebAppInfo(url=settings.WEBAPP_URL)
        await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="PayDesk", web_app=web_app))
