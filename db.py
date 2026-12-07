"""دیتابیس SQLite برای نگهداری اطلاعات کاربران ربات.

هر کاربر دو شناسه دارد:

* ``telegram_id`` — شناسهٔ عددی تلگرام، کلید اصلی و یکتا.
* ``user_id`` — شناسهٔ هشت‌حرفی خود ربات (حرف و رقم) که یکتاست و با دستور
  ``/user_id`` پروفایل همان فرد نمایش داده می‌شود.

رابطه‌های اجتماعی (دنبال‌کردن و لایک) در جدول user_links ذخیره می‌شوند تا هم
شمارش سریع باشد و هم فهرست کامل هر طرف به‌راحتی به دست بیاید.
"""

from __future__ import annotations

import os
import secrets
import sqlite3
import string
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator, Sequence

import aiosqlite

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("DB_PATH", "").strip() or BASE_DIR / "data" / "bot.db")

# ستون‌هایی که update_user اجازهٔ تغییرشان را دارد.
USER_FIELDS = {
    "name",
    "registration",
    "gender",
    "age",
    "province",
    "city",
    "state",
    "coins",
    "subscription_status",
    "profile_photo_id",
    "filter_age_min",
    "filter_age_max",
    "filter_province",
    "filter_city",
    "filter_chat_status",
}

PUBLIC_ID_LENGTH = 8
PUBLIC_ID_ALPHABET = string.ascii_letters + string.digits

STATE_IDLE = "idle"
STATE_SEARCHING = "searching"
# حالت نوشتن پیام دایرکت در وسط چت؛ چت قطع نمی‌شود.
STATE_CHAT_DM = "chat-dm"
STATE_CHATTING = "chatting"
STATE_ASK_GENDER = "ask-gender"
STATE_ASK_AGE = "ask-age"
STATE_ASK_NAME = "ask-name"
STATE_EDIT_NAME = "edit-name"
STATE_EDIT_AGE = "edit-age"
STATE_EDIT_PROVINCE = "edit-province"
STATE_EDIT_CITY = "edit-city"
# گرفتن بازهٔ سنی جست‌وجوی فیلتر شده.
STATE_FILTER_AGE_MIN = "filter-age-min"
STATE_FILTER_AGE_MAX = "filter-age-max"
# کاربر در بخش مخفی ادمین است.
STATE_ADMIN = "admin"
STATE_ADMIN_BAN = "admin-ban"
STATE_ADMIN_UNBAN = "admin-unban"
STATE_ADMIN_COINS = "admin-coins"
STATE_ADMIN_SUB = "admin-sub"
STATE_ADMIN_INFO = "admin-info"

# فیلتر جست‌وجو که کاربر با آن در صف نشسته است.
FILTER_RANDOM = "random"
FILTER_GIRL = "girl"
FILTER_BOY = "boy"
FILTER_CUSTOM = "filtered"

FILTER_GENDERS = {FILTER_GIRL: "female", FILTER_BOY: "male"}

# وضعیت چت در فیلتر جست‌وجو: همه یا فقط آزادها (بدون چت).
FILTER_CHAT_ANY = "any"
FILTER_CHAT_FREE = "free"

# state ارسال پیام دایرکت به شکل dm:<telegram_id> ذخیره می‌شود.
STATE_DM_PREFIX = "dm:"

SUBSCRIPTION_FREE = "free"
SUBSCRIPTION_VIP = "vip"
SUBSCRIPTION_ULTIMATE = "ultimate"

SUBSCRIPTIONS = (SUBSCRIPTION_FREE, SUBSCRIPTION_VIP, SUBSCRIPTION_ULTIMATE)

LINK_FOLLOW = "follow"
LINK_LIKE = "like"

SCHEMA = """
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS users (
    telegram_id         INTEGER PRIMARY KEY,
    user_id             TEXT NOT NULL UNIQUE,
    name                TEXT DEFAULT NULL,
    registration        INTEGER NOT NULL DEFAULT 0,
    gender              TEXT CHECK (gender IS NULL OR gender IN ('male', 'female', 'other')),
    age                 INTEGER CHECK (age IS NULL OR age BETWEEN 1 AND 120),
    province            TEXT,
    city                TEXT,
    state               TEXT NOT NULL DEFAULT 'idle',
    coins               INTEGER NOT NULL DEFAULT 0 CHECK (coins >= 0),
    subscription_status TEXT NOT NULL DEFAULT 'free',
    profile_photo_id    TEXT,
    partner_id          INTEGER,
    search_filter       TEXT NOT NULL DEFAULT 'random',
    filter_age_min      INTEGER,
    filter_age_max      INTEGER,
    filter_province     TEXT,
    filter_city         TEXT,
    filter_chat_status  TEXT NOT NULL DEFAULT 'any',
    is_banned           INTEGER NOT NULL DEFAULT 0,
    banned_until        TEXT,
    created_at          TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at          TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS user_links (
    kind       TEXT NOT NULL CHECK (kind IN ('follow', 'like')),
    source_id  INTEGER NOT NULL REFERENCES users(telegram_id) ON DELETE CASCADE,
    target_id  INTEGER NOT NULL REFERENCES users(telegram_id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (kind, source_id, target_id),
    CHECK (source_id <> target_id)
);

CREATE INDEX IF NOT EXISTS idx_user_links_target ON user_links (kind, target_id);

CREATE TABLE IF NOT EXISTS chat_requests (
    sender_id  INTEGER NOT NULL REFERENCES users(telegram_id) ON DELETE CASCADE,
    target_id  INTEGER NOT NULL REFERENCES users(telegram_id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (sender_id, target_id),
    CHECK (sender_id <> target_id)
);

CREATE INDEX IF NOT EXISTS idx_chat_requests_target ON chat_requests (target_id);

CREATE TABLE IF NOT EXISTS user_blocks (
    blocker_id INTEGER NOT NULL REFERENCES users(telegram_id) ON DELETE CASCADE,
    blocked_id INTEGER NOT NULL REFERENCES users(telegram_id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (blocker_id, blocked_id),
    CHECK (blocker_id <> blocked_id)
);

-- آدرس عمومی عکس پروفایل برای نمایش در لیست کشویی؛ کلید همان file_id تلگرام است.
CREATE TABLE IF NOT EXISTS photo_thumbnails (
    file_id    TEXT PRIMARY KEY,
    url        TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def generate_user_id() -> str:
    """یک شناسهٔ تصادفی هشت‌حرفی از حرف و رقم می‌سازد."""
    return "".join(secrets.choice(PUBLIC_ID_ALPHABET) for _ in range(PUBLIC_ID_LENGTH))


@asynccontextmanager
async def _connect() -> AsyncIterator[aiosqlite.Connection]:
    """یک اتصال تازه باز می‌کند تا استفاده در هر event loop امن باشد."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = await aiosqlite.connect(DB_PATH)
    conn.row_factory = aiosqlite.Row
    await conn.execute("PRAGMA foreign_keys = ON")
    await conn.execute("PRAGMA busy_timeout = 5000")
    try:
        yield conn
        await conn.commit()
    except Exception:
        await conn.rollback()
        raise
    finally:
        await conn.close()


async def _unique_public_id(conn: aiosqlite.Connection) -> str:
    """شناسه‌ای می‌سازد که قبلاً در جدول نبوده است."""
    while True:
        public_id = generate_user_id()
        cursor = await conn.execute(
            "SELECT 1 FROM users WHERE user_id = ? COLLATE NOCASE", (public_id,)
        )
        if await cursor.fetchone() is None:
            return public_id


async def _insert_user(conn: aiosqlite.Connection, telegram_id: int) -> bool:
    """کاربر را با یک شناسهٔ یکتا می‌سازد؛ اگر از قبل بود False برمی‌گرداند."""
    for _ in range(10):
        try:
            await conn.execute(
                "INSERT INTO users (telegram_id, user_id) VALUES (?, ?)",
                (telegram_id, await _unique_public_id(conn)),
            )
            return True
        except sqlite3.IntegrityError:
            cursor = await conn.execute(
                "SELECT 1 FROM users WHERE telegram_id = ?", (telegram_id,)
            )
            if await cursor.fetchone() is not None:
                return False
    raise RuntimeError("ساخت شناسهٔ یکتا برای کاربر ناموفق بود")


async def init_db() -> None:
    """ساخت جدول‌ها و هم‌سو کردن دیتابیس‌های قدیمی."""
    async with _connect() as conn:
        await conn.executescript(SCHEMA)
        await _migrate(conn)


async def _migrate(conn: aiosqlite.Connection) -> None:
    cursor = await conn.execute("PRAGMA table_info(users)")
    columns = {row["name"] for row in await cursor.fetchall()}

    # دیتابیس‌های قدیمی: شناسهٔ تلگرام در ستون user_id ذخیره شده بود.
    if "telegram_id" not in columns:
        await conn.execute("ALTER TABLE users RENAME COLUMN user_id TO telegram_id")
        cursor = await conn.execute("PRAGMA table_info(users)")
        columns = {row["name"] for row in await cursor.fetchall()}

    if "partner_id" not in columns:
        await conn.execute("ALTER TABLE users ADD COLUMN partner_id INTEGER")

    if "search_filter" not in columns:
        await conn.execute(
            "ALTER TABLE users ADD COLUMN search_filter TEXT NOT NULL DEFAULT 'random'"
        )

    if "registration" not in columns:
        await conn.execute(
            "ALTER TABLE users ADD COLUMN registration INTEGER NOT NULL DEFAULT 0"
        )

    for column, definition in (
        ("filter_age_min", "INTEGER"),
        ("filter_age_max", "INTEGER"),
        ("filter_province", "TEXT"),
        ("filter_city", "TEXT"),
        ("filter_chat_status", "TEXT NOT NULL DEFAULT 'any'"),
        ("is_banned", "INTEGER NOT NULL DEFAULT 0"),
        ("banned_until", "TEXT"),
    ):
        if column not in columns:
            await conn.execute(f"ALTER TABLE users ADD COLUMN {column} {definition}")

    if "name_confirmed" in columns:
        await conn.execute("ALTER TABLE users DROP COLUMN name_confirmed")

    if "country" in columns:
        await conn.execute("ALTER TABLE users DROP COLUMN country")

    # اشتراک قدیمی «premium» جای خود را به «vip» داده است.
    await conn.execute(
        "UPDATE users SET subscription_status = ? WHERE subscription_status = 'premium'",
        (SUBSCRIPTION_VIP,),
    )

    if "user_id" not in columns:
        await conn.execute("ALTER TABLE users ADD COLUMN user_id TEXT")

    # پرکردن شناسهٔ ربات برای رکوردهای قدیمی.
    cursor = await conn.execute(
        "SELECT telegram_id FROM users WHERE user_id IS NULL OR user_id = ''"
    )
    for row in await cursor.fetchall():
        await conn.execute(
            "UPDATE users SET user_id = ? WHERE telegram_id = ?",
            (await _unique_public_id(conn), row["telegram_id"]),
        )

    await conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_users_user_id ON users (user_id)"
    )


async def _fetch_user(
    conn: aiosqlite.Connection, telegram_id: int
) -> dict[str, Any] | None:
    cursor = await conn.execute(
        "SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)
    )
    row = await cursor.fetchone()
    return dict(row) if row else None


async def get_or_create_user(telegram_id: int) -> dict[str, Any]:
    """کاربر را با شناسهٔ رباتش برمی‌گرداند و اگر نبود می‌سازد."""
    async with _connect() as conn:
        user = await _fetch_user(conn, telegram_id)
        if user is None:
            await _insert_user(conn, telegram_id)
            user = await _fetch_user(conn, telegram_id)
    assert user is not None
    return user


async def get_user(telegram_id: int) -> dict[str, Any] | None:
    async with _connect() as conn:
        return await _fetch_user(conn, telegram_id)


async def get_user_by_user_id(user_id: str) -> dict[str, Any] | None:
    """کاربر را با شناسهٔ هشت‌حرفی ربات پیدا می‌کند (به بزرگی/کوچکی حروف حساس نیست)."""
    async with _connect() as conn:
        cursor = await conn.execute(
            "SELECT * FROM users WHERE user_id = ? COLLATE NOCASE", (user_id.strip(),)
        )
        row = await cursor.fetchone()
    return dict(row) if row else None


async def update_user(telegram_id: int, **fields: Any) -> dict[str, Any] | None:
    """به‌روزرسانی فیلدهای مجاز پروفایل و برگرداندن رکورد جدید."""
    unknown = set(fields) - USER_FIELDS
    if unknown:
        raise ValueError(f"فیلد نامعتبر: {', '.join(sorted(unknown))}")
    if not fields:
        return await get_user(telegram_id)

    columns = ", ".join(f"{column} = ?" for column in fields)
    values = [*fields.values(), telegram_id]
    async with _connect() as conn:
        await conn.execute(
            f"UPDATE users SET {columns}, updated_at = datetime('now') "
            f"WHERE telegram_id = ?",
            values,
        )
        return await _fetch_user(conn, telegram_id)


async def set_state(telegram_id: int, state: str) -> None:
    await update_user(telegram_id, state=state)


async def join_search(telegram_id: int, search_filter: str) -> int | None:
    """
    کاربر را در صف جست‌وجو می‌گذارد و اگر کسی مناسب بود، همان لحظه جفتشان می‌کند.

    شناسهٔ تلگرام هم‌صحبتی که پیدا شد برمی‌گردد؛ اگر کسی نبود None.
    """
    wanted_gender = FILTER_GENDERS.get(search_filter)
    async with _connect() as conn:
        await _insert_user(conn, telegram_id)
        await conn.execute(
            "UPDATE users SET state = ?, search_filter = ?, partner_id = NULL, "
            "updated_at = datetime('now') WHERE telegram_id = ?",
            (STATE_SEARCHING, search_filter, telegram_id),
        )

        seeker = await _fetch_user(conn, telegram_id)
        seeker_gender = seeker["gender"] if seeker else None

        # فقط کسانی که در صف هستند، جنسیتشان با فیلتر جوینده می‌خواند و
        # فیلتر خودشان هم با جوینده سازگار است.
        query = (
            "SELECT telegram_id FROM users "
            "WHERE state = ? AND telegram_id <> ? AND partner_id IS NULL "
            "AND is_banned = 0 "
            "AND (? = 0 OR gender = ?) "
            "AND (search_filter = ? "
            "     OR (search_filter = ? AND ? = 'female') "
            "     OR (search_filter = ? AND ? = 'male')) "
            "ORDER BY RANDOM() LIMIT 1"
        )
        cursor = await conn.execute(
            query,
            (
                STATE_SEARCHING,
                telegram_id,
                1 if wanted_gender else 0,
                wanted_gender,
                FILTER_RANDOM,
                FILTER_GIRL,
                seeker_gender,
                FILTER_BOY,
                seeker_gender,
            ),
        )
        row = await cursor.fetchone()
        if row is None:
            return None

        partner_id = int(row["telegram_id"])
        # گرفتن قطعی هم‌صحبت؛ اگر همان لحظه کس دیگری او را برداشت، ادامه نمی‌دهیم.
        cursor = await conn.execute(
            "UPDATE users SET state = ?, partner_id = ?, search_filter = ?, "
            "updated_at = datetime('now') "
            "WHERE telegram_id = ? AND state = ? AND partner_id IS NULL",
            (STATE_CHATTING, telegram_id, FILTER_RANDOM, partner_id, STATE_SEARCHING),
        )
        if cursor.rowcount != 1:
            return None

        await conn.execute(
            "UPDATE users SET state = ?, partner_id = ?, search_filter = ?, "
            "updated_at = datetime('now') WHERE telegram_id = ?",
            (STATE_CHATTING, partner_id, FILTER_RANDOM, telegram_id),
        )
        return partner_id


async def save_chat_request(sender_id: int, target_id: int) -> None:
    """درخواست چت را ثبت (یا زمانش را تازه) می‌کند."""
    async with _connect() as conn:
        await conn.execute(
            "INSERT INTO chat_requests (sender_id, target_id) VALUES (?, ?) "
            "ON CONFLICT (sender_id, target_id) "
            "DO UPDATE SET created_at = datetime('now')",
            (sender_id, target_id),
        )


async def get_chat_request(sender_id: int, target_id: int) -> dict[str, Any] | None:
    """درخواست ذخیره‌شده با سن آن به ثانیه."""
    async with _connect() as conn:
        cursor = await conn.execute(
            "SELECT sender_id, target_id, created_at, "
            "CAST(strftime('%s', 'now') - strftime('%s', created_at) AS INTEGER) AS age "
            "FROM chat_requests WHERE sender_id = ? AND target_id = ?",
            (sender_id, target_id),
        )
        row = await cursor.fetchone()
        return dict(row) if row is not None else None


async def delete_chat_request(sender_id: int, target_id: int) -> None:
    """درخواست چت را پاک می‌کند (قبول، رد یا منقضی شدن)."""
    async with _connect() as conn:
        await conn.execute(
            "DELETE FROM chat_requests WHERE sender_id = ? AND target_id = ?",
            (sender_id, target_id),
        )


async def find_user(identifier: str) -> dict[str, Any] | None:
    """کاربر را با شناسهٔ عددی تلگرام یا شناسهٔ هشت‌حرفی ربات پیدا می‌کند."""
    text = identifier.strip().lstrip("@/")
    if not text:
        return None
    if text.lstrip("-").isdigit():
        return await get_user(int(text))
    return await get_user_by_user_id(text)


async def ban_status(telegram_id: int) -> dict[str, Any] | None:
    """وضعیت بنِ فعال؛ بن منقضی‌شده همین‌جا پاک می‌شود."""
    async with _connect() as conn:
        cursor = await conn.execute(
            "SELECT is_banned, banned_until, "
            "CAST(strftime('%s', banned_until) - strftime('%s', 'now') AS INTEGER) AS seconds_left "
            "FROM users WHERE telegram_id = ?",
            (telegram_id,),
        )
        row = await cursor.fetchone()
        if row is None or not row["is_banned"]:
            return None

        seconds_left = row["seconds_left"]
        if row["banned_until"] is not None and seconds_left is not None and seconds_left <= 0:
            await conn.execute(
                "UPDATE users SET is_banned = 0, banned_until = NULL WHERE telegram_id = ?",
                (telegram_id,),
            )
            return None

        return dict(row)


async def ban_user(telegram_id: int, banned_until: str | None) -> dict[str, Any] | None:
    """کاربر را بن می‌کند، از چت/صف بیرون می‌آورد و هم‌صحبت قبلی‌اش را برمی‌گرداند."""
    async with _connect() as conn:
        user = await _fetch_user(conn, telegram_id)
        if user is None:
            return None

        partner_id = int(user["partner_id"]) if user["partner_id"] else None
        await conn.execute(
            "UPDATE users SET is_banned = 1, banned_until = ?, state = ?, "
            "partner_id = NULL, search_filter = ?, updated_at = datetime('now') "
            "WHERE telegram_id = ?",
            (banned_until, STATE_IDLE, FILTER_RANDOM, telegram_id),
        )

        if partner_id is not None:
            await conn.execute(
                "UPDATE users SET state = ?, partner_id = NULL, search_filter = ?, "
                "updated_at = datetime('now') WHERE telegram_id = ? AND partner_id = ?",
                (STATE_IDLE, FILTER_RANDOM, partner_id, telegram_id),
            )

        result = dict(user)
        result["partner_id"] = partner_id
        return result


async def unban_user(telegram_id: int) -> bool:
    """بن کاربر را برمی‌دارد؛ اگر کاربری بن نبود False."""
    async with _connect() as conn:
        cursor = await conn.execute(
            "UPDATE users SET is_banned = 0, banned_until = NULL, "
            "updated_at = datetime('now') WHERE telegram_id = ? AND is_banned = 1",
            (telegram_id,),
        )
        return cursor.rowcount == 1


async def admin_stats() -> dict[str, int]:
    """آمار کلی ربات برای پنل ادمین."""
    async with _connect() as conn:
        cursor = await conn.execute(
            "SELECT "
            "COUNT(*) AS total, "
            "COALESCE(SUM(registration), 0) AS registered, "
            "COALESCE(SUM(CASE WHEN is_banned = 1 AND "
            "  (banned_until IS NULL OR banned_until > datetime('now')) "
            "  THEN 1 ELSE 0 END), 0) AS banned, "
            "COALESCE(SUM(CASE WHEN state = 'chatting' THEN 1 ELSE 0 END), 0) AS chatting, "
            "COALESCE(SUM(CASE WHEN state = 'searching' THEN 1 ELSE 0 END), 0) AS searching, "
            "COALESCE(SUM(CASE WHEN subscription_status = 'vip' THEN 1 ELSE 0 END), 0) AS vip, "
            "COALESCE(SUM(CASE WHEN subscription_status = 'ultimate' THEN 1 ELSE 0 END), 0) AS ultimate "
            "FROM users"
        )
        row = await cursor.fetchone()
        return {key: int(row[key]) for key in row.keys()} if row else {}


async def start_chat(first_id: int, second_id: int) -> bool:
    """دو کاربر را بدون صف به هم وصل می‌کند.

    اگر یکی از آن‌ها از قبل در چت باشد، هیچ چیزی تغییر نمی‌کند و False.
    """
    if first_id == second_id:
        return False

    async with _connect() as conn:
        await _insert_user(conn, first_id)
        await _insert_user(conn, second_id)

        cursor = await conn.execute(
            "SELECT telegram_id, state FROM users WHERE telegram_id IN (?, ?)",
            (first_id, second_id),
        )
        rows = await cursor.fetchall()
        if len(rows) != 2:
            return False
        if any(row["state"] == STATE_CHATTING for row in rows):
            return False

        await conn.execute(
            "UPDATE users SET state = ?, partner_id = ?, search_filter = ?, "
            "updated_at = datetime('now') WHERE telegram_id = ?",
            (STATE_CHATTING, second_id, FILTER_RANDOM, first_id),
        )
        await conn.execute(
            "UPDATE users SET state = ?, partner_id = ?, search_filter = ?, "
            "updated_at = datetime('now') WHERE telegram_id = ?",
            (STATE_CHATTING, first_id, FILTER_RANDOM, second_id),
        )
        return True


async def end_chat(telegram_id: int) -> int | None:
    """چت را برای هر دو طرف تمام می‌کند و شناسهٔ هم‌صحبت قبلی را برمی‌گرداند."""
    async with _connect() as conn:
        user = await _fetch_user(conn, telegram_id)
        partner_id = int(user["partner_id"]) if user and user["partner_id"] else None

        await conn.execute(
            "UPDATE users SET state = ?, partner_id = NULL, search_filter = ?, "
            "updated_at = datetime('now') WHERE telegram_id = ?",
            (STATE_IDLE, FILTER_RANDOM, telegram_id),
        )
        if partner_id is not None:
            await conn.execute(
                "UPDATE users SET state = ?, partner_id = NULL, search_filter = ?, "
                "updated_at = datetime('now') WHERE telegram_id = ?",
                (STATE_IDLE, FILTER_RANDOM, partner_id),
            )
        return partner_id


async def leave_search(telegram_id: int, keep_filter: bool = False) -> None:
    """خروج از صف جست‌وجو.

    با `keep_filter=True` فیلتر آخر حفظ می‌شود تا دکمهٔ «جست و جوی دوباره» همان
    نوع جست‌وجو را تکرار کند.
    """
    async with _connect() as conn:
        await conn.execute(
            "UPDATE users SET state = CASE WHEN state = ? THEN ? ELSE state END, "
            "search_filter = CASE WHEN ? THEN search_filter ELSE ? END, "
            "updated_at = datetime('now') "
            "WHERE telegram_id = ?",
            (
                STATE_SEARCHING,
                STATE_IDLE,
                1 if keep_filter else 0,
                FILTER_RANDOM,
                telegram_id,
            ),
        )


async def set_name(telegram_id: int, name: str) -> dict[str, Any] | None:
    """ثبت نامی که خود کاربر وارد کرده است."""
    async with _connect() as conn:
        await _insert_user(conn, telegram_id)
        await conn.execute(
            "UPDATE users SET name = ?, "
            "state = CASE WHEN state = ? THEN ? ELSE state END, "
            "updated_at = datetime('now') WHERE telegram_id = ?",
            (name, STATE_ASK_NAME, STATE_IDLE, telegram_id),
        )
        return await _fetch_user(conn, telegram_id)


async def add_coins(telegram_id: int, amount: int) -> dict[str, Any] | None:
    """افزودن/کاستن سکه؛ موجودی هرگز منفی نمی‌شود."""
    async with _connect() as conn:
        await _insert_user(conn, telegram_id)
        await conn.execute(
            "UPDATE users SET coins = MAX(0, coins + ?), updated_at = datetime('now') "
            "WHERE telegram_id = ?",
            (amount, telegram_id),
        )
        return await _fetch_user(conn, telegram_id)


async def set_subscription_status(telegram_id: int, status: str) -> None:
    if status not in SUBSCRIPTIONS:
        raise ValueError(f"اشتراک نامعتبر: {status}")
    await update_user(telegram_id, subscription_status=status)


async def set_profile_photo(telegram_id: int, file_id: str) -> None:
    await update_user(telegram_id, profile_photo_id=file_id)


async def get_photo_thumbnail(file_id: str) -> str | None:
    """آدرس عمومی کش‌شدهٔ عکس این file_id (اگر قبلاً آپلود شده باشد)."""
    async with _connect() as conn:
        cursor = await conn.execute(
            "SELECT url FROM photo_thumbnails WHERE file_id = ?", (file_id,)
        )
        row = await cursor.fetchone()
    return str(row["url"]) if row else None


async def set_photo_thumbnail(file_id: str, url: str) -> None:
    """ذخیرهٔ آدرس عمومی عکس تا دفعهٔ بعد دوباره آپلود نشود."""
    async with _connect() as conn:
        await conn.execute(
            "INSERT OR REPLACE INTO photo_thumbnails (file_id, url) VALUES (?, ?)",
            (file_id, url),
        )


async def _add_link(kind: str, source_id: int, target_id: int) -> None:
    if source_id == target_id:
        raise ValueError("کاربر نمی‌تواند با خودش رابطه بسازد.")
    async with _connect() as conn:
        await _insert_user(conn, source_id)
        await _insert_user(conn, target_id)
        await conn.execute(
            "INSERT OR IGNORE INTO user_links (kind, source_id, target_id) VALUES (?, ?, ?)",
            (kind, source_id, target_id),
        )


async def _remove_link(kind: str, source_id: int, target_id: int) -> None:
    async with _connect() as conn:
        await conn.execute(
            "DELETE FROM user_links WHERE kind = ? AND source_id = ? AND target_id = ?",
            (kind, source_id, target_id),
        )


async def _link_ids(kind: str, column: str, telegram_id: int) -> list[int]:
    assert column in {"source_id", "target_id"}
    async with _connect() as conn:
        cursor = await conn.execute(
            f"SELECT {'target_id' if column == 'source_id' else 'source_id'} "
            f"FROM user_links WHERE kind = ? AND {column} = ? ORDER BY created_at DESC",
            (kind, telegram_id),
        )
        rows = await cursor.fetchall()
    return [int(row[0]) for row in rows]


async def follow(source_id: int, target_id: int) -> None:
    await _add_link(LINK_FOLLOW, source_id, target_id)


async def unfollow(source_id: int, target_id: int) -> None:
    await _remove_link(LINK_FOLLOW, source_id, target_id)


async def like(source_id: int, target_id: int) -> None:
    await _add_link(LINK_LIKE, source_id, target_id)


async def unlike(source_id: int, target_id: int) -> None:
    await _remove_link(LINK_LIKE, source_id, target_id)


async def followers(telegram_id: int) -> list[int]:
    """کسانی که این کاربر را دنبال می‌کنند."""
    return await _link_ids(LINK_FOLLOW, "target_id", telegram_id)


async def following(telegram_id: int) -> list[int]:
    """کسانی که این کاربر دنبالشان می‌کند."""
    return await _link_ids(LINK_FOLLOW, "source_id", telegram_id)


async def likers(telegram_id: int) -> list[int]:
    """کسانی که این کاربر را لایک کرده‌اند."""
    return await _link_ids(LINK_LIKE, "target_id", telegram_id)


async def liked_users(telegram_id: int) -> list[int]:
    """کسانی که این کاربر لایکشان کرده است."""
    return await _link_ids(LINK_LIKE, "source_id", telegram_id)


async def _has_link(kind: str, source_id: int, target_id: int) -> bool:
    async with _connect() as conn:
        cursor = await conn.execute(
            "SELECT 1 FROM user_links WHERE kind = ? AND source_id = ? AND target_id = ?",
            (kind, source_id, target_id),
        )
        return await cursor.fetchone() is not None


async def is_following(source_id: int, target_id: int) -> bool:
    return await _has_link(LINK_FOLLOW, source_id, target_id)


async def is_liking(source_id: int, target_id: int) -> bool:
    return await _has_link(LINK_LIKE, source_id, target_id)


async def block(blocker_id: int, blocked_id: int) -> None:
    """بلاک کردن یک کاربر؛ بلاک هر طرف برای هر دو طرف معنا دارد."""
    if blocker_id == blocked_id:
        raise ValueError("کاربر نمی‌تواند خودش را بلاک کند.")
    async with _connect() as conn:
        await _insert_user(conn, blocker_id)
        await _insert_user(conn, blocked_id)
        await conn.execute(
            "INSERT OR IGNORE INTO user_blocks (blocker_id, blocked_id) VALUES (?, ?)",
            (blocker_id, blocked_id),
        )


async def unblock(blocker_id: int, blocked_id: int) -> None:
    async with _connect() as conn:
        await conn.execute(
            "DELETE FROM user_blocks WHERE blocker_id = ? AND blocked_id = ?",
            (blocker_id, blocked_id),
        )


async def blocked_users(blocker_id: int) -> list[int]:
    """کسانی که این کاربر بلاک کرده است."""
    async with _connect() as conn:
        cursor = await conn.execute(
            "SELECT blocked_id FROM user_blocks WHERE blocker_id = ? ORDER BY created_at DESC",
            (blocker_id,),
        )
        rows = await cursor.fetchall()
    return [int(row[0]) for row in rows]


async def is_blocked(blocker_id: int, blocked_id: int) -> bool:
    async with _connect() as conn:
        cursor = await conn.execute(
            "SELECT 1 FROM user_blocks WHERE blocker_id = ? AND blocked_id = ?",
            (blocker_id, blocked_id),
        )
        return await cursor.fetchone() is not None


async def is_blocked_either(first_id: int, second_id: int) -> bool:
    """آیا یکی از دو طرف دیگری را بلاک کرده است؟"""
    return await is_blocked(first_id, second_id) or await is_blocked(second_id, first_id)


async def search_profiles(
    viewer_id: int,
    age_min: int | None = None,
    age_max: int | None = None,
    provinces: Sequence[str] | None = None,
    cities: Sequence[str] | None = None,
    chat_status: str = FILTER_CHAT_ANY,
    limit: int = 10,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    """کاربران ثبت‌نام‌کردهٔ مطابق فیلتر جست‌وجوی فیلتر شده + تعداد کلشان."""
    conditions = ["registration = 1", "telegram_id <> ?", "is_banned = 0"]
    params: list[Any] = [viewer_id]

    if age_min is not None:
        conditions.append("age >= ?")
        params.append(age_min)
    if age_max is not None:
        conditions.append("age <= ?")
        params.append(age_max)
    if provinces:
        conditions.append(f"province IN ({','.join('?' * len(provinces))})")
        params.extend(provinces)
    if cities:
        conditions.append(f"city IN ({','.join('?' * len(cities))})")
        params.extend(cities)
    if chat_status == FILTER_CHAT_FREE:
        conditions.append("state = ?")
        params.append(STATE_IDLE)

    where = " AND ".join(conditions)
    async with _connect() as conn:
        cursor = await conn.execute(
            f"SELECT COUNT(*) AS total FROM users WHERE {where}", params
        )
        row = await cursor.fetchone()
        total = int(row["total"]) if row else 0

        cursor = await conn.execute(
            f"SELECT telegram_id, user_id, name, age, city, province, state, gender, "
            f"profile_photo_id "
            f"FROM users WHERE {where} "
            f"ORDER BY updated_at DESC, telegram_id DESC LIMIT ? OFFSET ?",
            [*params, limit, offset],
        )
        rows = await cursor.fetchall()
    return [dict(row) for row in rows], total


async def get_user_summaries(
    telegram_ids: Sequence[int],
) -> dict[int, dict[str, Any]]:
    """خلاصهٔ چند کاربر (نام، سن، شهر و شناسهٔ ربات) را با یک کوئری برمی‌گرداند."""
    ids = list(dict.fromkeys(int(telegram_id) for telegram_id in telegram_ids))
    if not ids:
        return {}
    placeholders = ",".join("?" * len(ids))
    async with _connect() as conn:
        cursor = await conn.execute(
            f"SELECT telegram_id, user_id, name, age, city FROM users "
            f"WHERE telegram_id IN ({placeholders})",
            ids,
        )
        rows = await cursor.fetchall()
    return {
        int(row["telegram_id"]): {
            "user_id": row["user_id"],
            "name": row["name"],
            "age": row["age"],
            "city": row["city"],
        }
        for row in rows
    }


async def link_counts(telegram_id: int) -> dict[str, int]:
    async with _connect() as conn:
        cursor = await conn.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM user_links WHERE kind = 'follow' AND target_id = :u) AS followers,
                (SELECT COUNT(*) FROM user_links WHERE kind = 'follow' AND source_id = :u) AS following,
                (SELECT COUNT(*) FROM user_links WHERE kind = 'like'   AND target_id = :u) AS likes_received,
                (SELECT COUNT(*) FROM user_links WHERE kind = 'like'   AND source_id = :u) AS likes_given
            """,
            {"u": telegram_id},
        )
        row = await cursor.fetchone()
    return (
        dict(row)
        if row
        else {"followers": 0, "following": 0, "likes_received": 0, "likes_given": 0}
    )


async def get_profile(telegram_id: int) -> dict[str, Any] | None:
    """اطلاعات کامل یک کاربر: فیلدهای پروفایل + شمارش‌ها + فهرست شناسه‌ها."""
    user = await get_user(telegram_id)
    if user is None:
        return None

    profile: dict[str, Any] = dict(user)
    profile.update(await link_counts(telegram_id))
    profile["follower_ids"] = await followers(telegram_id)
    profile["following_ids"] = await following(telegram_id)
    profile["liker_ids"] = await likers(telegram_id)
    profile["liked_ids"] = await liked_users(telegram_id)
    return profile
