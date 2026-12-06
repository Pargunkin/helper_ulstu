"""Обработчики меню, звонков и карты."""

from aiogram import Router

from handlers.logic import bells, leaders, menu, navigation

router = Router()
router.include_router(menu.router)
router.include_router(bells.router)
router.include_router(navigation.router)
router.include_router(leaders.router)
