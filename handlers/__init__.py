from __future__ import annotations

from aiogram import Router

from handlers.admin import router as admin_router
from handlers.chat import router as chat_router
from handlers.chat_request import router as chat_request_router
from handlers.connect import router as connect_router
from handlers.filtered import router as filtered_router
from handlers.lookup import router as lookup_router
from handlers.onboarding import router as onboarding_router
from handlers.profile_edit import router as profile_edit_router
from handlers.menu import router as menu_router
from handlers.start import router as start_router


def setup_routers() -> Router:
    root = Router(name="root")
    root.include_routers(
        admin_router,
        start_router,
        profile_edit_router,
        lookup_router,
        menu_router,
        connect_router,
        filtered_router,
        chat_router,
        chat_request_router,
        onboarding_router,
    )
    return root
