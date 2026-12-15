"""Message and callback handlers."""

from aiogram import Router

from bot.handlers.callbacks import router as callbacks_router
from bot.handlers.commands import router as commands_router
from bot.handlers.link_handler import router as link_router

router = Router()
router.include_routers(commands_router, link_router, callbacks_router)
