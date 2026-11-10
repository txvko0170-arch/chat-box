from __future__ import annotations

from aiogram import Router

from handlers.connect import router as connect_router
from handlers.gender import router as gender_router
from handlers.menu import router as menu_router
from handlers.start import router as start_router


def setup_routers() -> Router:
    root = Router(name="root")
    root.include_routers(start_router, menu_router, connect_router, gender_router)
    return root
