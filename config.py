"""خواندن و اعتبارسنجی تنظیمات ربات از فایل .env"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# سرویس کوچکی که عکس پروفایل را برای نمایش در لیست کشویی عمومی می‌کند.
# با THUMBNAIL_BASE_URL در .env قابل تغییر است؛ مقدار off آن را خاموش می‌کند.
DEFAULT_THUMBNAIL_BASE_URL = "https://profile-thumbs-ofr5az-preview.freebuff.site"


@dataclass(frozen=True)
class Config:
    bot_token: str
    run_mode: str  # polling | webhook
    webhook_base_url: str
    webhook_path: str
    webhook_secret: str
    host: str
    port: int
    drop_pending_updates: bool
    proxy_url: str
    default_avatar_male: str = ""
    default_avatar_female: str = ""
    thumbnail_base_url: str = DEFAULT_THUMBNAIL_BASE_URL
    admin_ids: tuple[int, ...] = ()

    def is_admin(self, telegram_id: int | None) -> bool:
        """آیا این شناسهٔ تلگرام در فهرست ادمین‌ها است؟"""
        return telegram_id is not None and int(telegram_id) in self.admin_ids

    def default_avatar(self, gender: str) -> str:
        """شناسهٔ عکس پیش‌فرض برای جنسیت داده‌شده (اگر تنظیم شده باشد)."""
        return self.default_avatar_male if gender == "male" else self.default_avatar_female

    @property
    def webhook_url(self) -> str:
        return f"{self.webhook_base_url.rstrip('/')}/{self.webhook_path.lstrip('/')}"


class ConfigError(RuntimeError):
    """خطای تنظیمات که باید به کاربر نمایش داده شود."""


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None or not value.strip():
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _as_id_list(value: str | None) -> tuple[int, ...]:
    """فهرست شناسه‌های عددی جداشده با کاما یا فاصله را می‌خواند."""
    if not value:
        return ()
    ids = []
    for chunk in value.replace(",", " ").split():
        if chunk.lstrip("-").isdigit():
            ids.append(int(chunk))
    return tuple(dict.fromkeys(ids))


def _thumbnail_base_url() -> str:
    """آدرس سرویس عکس پروفایل؛ با off خاموش می‌شود."""
    raw = os.getenv("THUMBNAIL_BASE_URL", "").strip()
    if raw.lower() in {"off", "0", "false", "none"}:
        return ""
    return (raw or DEFAULT_THUMBNAIL_BASE_URL).rstrip("/")


def load_config() -> Config:
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise ConfigError("BOT_TOKEN تنظیم نشده است؛ آن را در فایل .env قرار دهید.")

    run_mode = os.getenv("RUN_MODE", "polling").strip().lower()
    if run_mode not in {"polling", "webhook"}:
        raise ConfigError("RUN_MODE فقط می‌تواند polling یا webhook باشد.")

    base_url = os.getenv("WEBHOOK_BASE_URL", "").strip().rstrip("/")
    if run_mode == "webhook" and not base_url.startswith(("http://", "https://")):
        raise ConfigError(
            "در حالت webhook باید WEBHOOK_BASE_URL با دامنه‌ی کامل (https://...) تنظیم شود."
        )

    port_raw = os.getenv("PORT", "8080").strip() or "8080"
    try:
        port = int(port_raw)
    except ValueError as exc:
        raise ConfigError("PORT باید یک عدد باشد.") from exc

    proxy_url = os.getenv("PROXY_URL", "").strip()
    if proxy_url and not proxy_url.startswith(
        ("socks5://", "socks5h://", "socks4://", "http://", "https://")
    ):
        raise ConfigError(
            "PROXY_URL باید با socks5:// یا http:// شروع شود، مثلاً socks5://127.0.0.1:10808"
        )

    return Config(
        admin_ids=_as_id_list(os.getenv("ADMIN_IDS")),
        bot_token=token,
        run_mode=run_mode,
        webhook_base_url=base_url,
        webhook_path=os.getenv("WEBHOOK_PATH", "/webhook").strip() or "/webhook",
        webhook_secret=os.getenv("WEBHOOK_SECRET", "").strip(),
        host=os.getenv("HOST", "0.0.0.0").strip() or "0.0.0.0",
        port=port,
        drop_pending_updates=_as_bool(os.getenv("DROP_PENDING_UPDATES")),
        proxy_url=proxy_url,
        default_avatar_male=os.getenv("DEFAULT_AVATAR_MALE", "").strip(),
        default_avatar_female=os.getenv("DEFAULT_AVATAR_FEMALE", "").strip(),
        thumbnail_base_url=_thumbnail_base_url(),
    )
