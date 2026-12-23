from aiogram import Router

from handlers.logic import bells, fallback, leaders, menu, navigation, timetable

router = Router()
router.include_router(leaders.router)
router.include_router(timetable.router)
router.include_router(menu.router)
router.include_router(bells.router)
router.include_router(navigation.router)
router.include_router(fallback.router)
