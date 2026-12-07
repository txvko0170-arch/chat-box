"""آدرس عمومی عکس پروفایل برای نمایش در «لیست کشویی» تلگرام.

تلگرام در نتایج inline فقط آدرس عمومی عکس (``thumbnail_url``) را قبول می‌کند و
فایل ذخیره‌شده روی خود تلگرام آدرس عمومی ندارد. پس عکس پروفایل هر کاربر
یک‌بار از تلگرام دانلود و روی سرویس کوچک ``thumb_service`` آپلود می‌شود؛
آدرس برگشتی کنار همان ``file_id`` در دیتابیس کش می‌شود تا فقط یک‌بار آپلود
شود.

اگر سرویس در دسترس نباشد (یا ``THUMBNAIL_BASE_URL=off`` باشد) هیچ خطایی
نمی‌دهد؛ لیست کشویی فقط بدون عکس نشان داده می‌شود.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import aiohttp

import db
from config import Config

logger = logging.getLogger(__name__)

UPLOAD_PATH = "/upload"
UPLOAD_KEY = "f0c9a1d4b7e24c8f9b3a6d5e1c7b8a94"
MAX_BYTES = 2 * 1024 * 1024
# تلگرام برای thumbnail_url فقط عکس jpeg تا ۲۰۰ کیلوبایت را قبول می‌کند؛
# عکس بزرگ‌تر ممکن است کل پاسخ inline را رد کند، پس اصلاً فرستاده نمی‌شود.
MAX_THUMB_BYTES = 200 * 1024
UPLOAD_TIMEOUT = aiohttp.ClientTimeout(total=20)
# فقط چند آپلود هم‌زمان تا دانلود ۵۰ عکس با هم شبکه را قفل نکند.
MAX_CONCURRENT = 6

# file_id عکس‌هایی که همین حالا در حال آپلودند تا دوباره آپلود نشوند.
_inflight: dict[str, asyncio.Task[str | None]] = {}
_semaphore: asyncio.Semaphore | None = None


def _limit() -> asyncio.Semaphore:
    """محدودکنندهٔ هم‌زمانی؛ بعد از بالا آمدن loop ساخته می‌شود."""
    global _semaphore
    if _semaphore is None:
        _semaphore = asyncio.Semaphore(MAX_CONCURRENT)
    return _semaphore


def _connector(proxy_url: str) -> Any | None:
    if proxy_url.startswith(("socks5://", "socks5h://", "socks4://")):
        from aiohttp_socks import ProxyConnector

        return ProxyConnector.from_url(proxy_url)
    return None


def _content_type(data: bytes) -> str:
    """نوع واقعی عکس از روی بایت‌های اولش."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return "image/jpeg"


async def _upload(config: Config, data: bytes) -> str | None:
    base = (config.thumbnail_base_url or "").rstrip("/")
    if not base:
        return None

    proxy = config.proxy_url
    connector = _connector(proxy) if proxy else None
    proxy_arg = None if connector is not None else (proxy or None)

    try:
        async with aiohttp.ClientSession(connector=connector) as session:
            async with session.post(
                base + UPLOAD_PATH,
                data=data,
                headers={
                    "content-type": _content_type(data),
                    "x-upload-key": UPLOAD_KEY,
                },
                proxy=proxy_arg,
                timeout=UPLOAD_TIMEOUT,
            ) as response:
                if response.status != 200:
                    logger.warning(
                        "آپلود عکس پروفایل ناموفق بود (HTTP %s)", response.status
                    )
                    return None
                payload = await response.json(content_type=None)
    except Exception:
        logger.warning("آپلود عکس پروفایل ناموفق بود", exc_info=True)
        return None

    url = str((payload or {}).get("url") or "")
    if not url.startswith("https://"):
        logger.warning("سرویس عکس آدرس معتبری برنگرداند: %r", url)
        return None
    return url


async def _build(bot: Any, config: Config, file_id: str) -> str | None:
    """عکس را از تلگرام می‌گیرد، آپلود می‌کند و آدرسش را کش می‌کند."""
    try:
        buffer = await bot.download(file_id)
        if buffer is None:
            return None
        data = buffer.read()
    except Exception:
        logger.warning("گرفتن عکس پروفایل با file_id ناموفق بود", exc_info=True)
        return None

    if not data:
        return None
    if len(data) > MAX_BYTES:
        logger.info("عکس پروفایل بزرگ‌تر از حد مجاز است: %s بایت", len(data))
        return None
    if len(data) > MAX_THUMB_BYTES:
        logger.info(
            "عکس پروفایل برای thumbnail بزرگ‌تر از ۲۰۰ کیلوبایت است: %s بایت",
            len(data),
        )
        return None

    url = await _upload(config, data)
    if url:
        await db.set_photo_thumbnail(file_id, url)
    return url


async def cached_for(config: Config, rows: list[dict[str, Any]]) -> dict[str, str]:
    """نگاشت ``file_id`` به آدرس، فقط از کش؛ هیچ دانلود یا آپلودی نمی‌کند.

    این تابع باید سریع باشد تا پاسخ inline معطل نماند.
    """
    if not config.thumbnail_base_url:
        return {}

    urls: dict[str, str] = {}
    seen: set[str] = set()
    for row in rows:
        file_id = row.get("profile_photo_id")
        if not file_id:
            continue
        key = str(file_id)
        if key in seen:
            continue
        seen.add(key)
        try:
            url = await db.get_photo_thumbnail(key)
        except Exception:
            logger.debug("خواندن کش عکس ناموفق بود", exc_info=True)
            continue
        if url:
            urls[key] = url
    return urls


async def ensure_thumbnail(bot: Any, config: Config, file_id: str | None) -> str | None:
    """آدرس عمومی عکس این ``file_id`` (از کش یا با آپلود تازه)."""
    if not file_id or not config.thumbnail_base_url:
        return None

    try:
        cached = await db.get_photo_thumbnail(file_id)
    except Exception:
        logger.debug("خواندن کش عکس ناموفق بود", exc_info=True)
        cached = None
    if cached:
        return cached

    task = _inflight.get(file_id)
    if task is None:
        async def run(key: str) -> str | None:
            async with _limit():
                return await _build(bot, config, key)

        task = asyncio.ensure_future(run(file_id))
        _inflight[file_id] = task
        task.add_done_callback(lambda _task, key=file_id: _inflight.pop(key, None))
    return await asyncio.shield(task)


async def thumbnails_for(
    bot: Any,
    config: Config,
    rows: list[dict[str, Any]],
    wait: float = 8.0,
) -> dict[str, str]:
    """نگاشت ``file_id`` به آدرس عمومی برای عکس‌های حاضر در نتایج.

    بیشتر از ``wait`` ثانیه صبر نمی‌کنیم؛ آپلودهای ناتمام در پس‌زمینه
    تمام می‌شوند و دفعهٔ بعد از کش می‌آیند.
    """
    if not config.thumbnail_base_url:
        return {}

    file_ids: list[str] = []
    for row in rows:
        file_id = row.get("profile_photo_id")
        if file_id and str(file_id) not in file_ids:
            file_ids.append(str(file_id))
    if not file_ids:
        return {}

    tasks = [
        asyncio.ensure_future(ensure_thumbnail(bot, config, file_id))
        for file_id in file_ids
    ]
    done, pending = await asyncio.wait(tasks, timeout=wait)
    if pending:
        logger.info("%s عکس در پس‌زمینه آپلود می‌شود", len(pending))

    urls: dict[str, str] = {}
    for file_id, task in zip(file_ids, tasks):
        if task not in done or task.cancelled() or task.exception() is not None:
            continue
        url = task.result()
        if url:
            urls[file_id] = url
    return urls
