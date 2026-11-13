"""دیتابیس SQLite برای نگهداری اطلاعات کاربران ربات.

هر کاربر با شناسهٔ عددی تلگرام (user_id) شناخته می‌شود. رابطه‌های اجتماعی
(دنبال‌کردن و لایک) در جدول user_links ذخیره می‌شوند تا هم شمارش سریع باشد و
هم فهرست کامل هر طرف به‌راحتی به دست بیاید.
"""

from __future__ import annotations

import os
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
    "country",
    "province",
    "city",
    "state",
    "coins",
    "subscription_status",
    "profile_photo_id",
}

STATE_IDLE = "idle"
STATE_SEARCHING = "searching"
STATE_CHATTING = "chatting"
STATE_ASK_GENDER = "ask-gender"
STATE_ASK_AGE = "ask-age"
STATE_ASK_NAME = "ask-name"

SUBSCRIPTION_FREE = "free"
SUBSCRIPTION_PREMIUM = "premium"

LINK_FOLLOW = "follow"
LINK_LIKE = "like"

SCHEMA = """
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS users (
    user_id             INTEGER PRIMARY KEY,
    name                TEXT DEFAULT NULL,
    registration        INTEGER NOT NULL DEFAULT 0,
    gender              TEXT CHECK (gender IS NULL OR gender IN ('male', 'female', 'other')),
    age                 INTEGER CHECK (age IS NULL OR age BETWEEN 1 AND 120),
    country             TEXT,
    province            TEXT,
    city                TEXT,
    state               TEXT NOT NULL DEFAULT 'idle',
    coins               INTEGER NOT NULL DEFAULT 0 CHECK (coins >= 0),
    subscription_status TEXT NOT NULL DEFAULT 'free',
    profile_photo_id    TEXT,
    created_at          TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at          TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS user_links (
    kind       TEXT NOT NULL CHECK (kind IN ('follow', 'like')),
    source_id  INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    target_id  INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (kind, source_id, target_id),
    CHECK (source_id <> target_id)
);

CREATE INDEX IF NOT EXISTS idx_user_links_target ON user_links (kind, target_id);
"""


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


async def init_db() -> None:
    """ساخت جدول‌ها در صورت نبود و اضافه‌کردن ستون‌های جدید به دیتابیس‌های قدیمی."""
    async with _connect() as conn:
        await conn.executescript(SCHEMA)
        # هم‌سو کردن دیتابیس‌هایی که با اسکیمای قبلی ساخته شده‌اند.
        cursor = await conn.execute("PRAGMA table_info(users)")
        columns = {row["name"] for row in await cursor.fetchall()}
        if "registration" not in columns:
            await conn.execute(
                "ALTER TABLE users ADD COLUMN registration INTEGER NOT NULL DEFAULT 0"
            )
        if "name_confirmed" in columns:
            await conn.execute("ALTER TABLE users DROP COLUMN name_confirmed")


async def _fetch_user(conn: aiosqlite.Connection, user_id: int) -> dict[str, Any] | None:
    cursor = await conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    row = await cursor.fetchone()
    return dict(row) if row else None


async def _ensure_user(conn: aiosqlite.Connection, user_id: int) -> None:
    await conn.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,))


async def get_or_create_user(user_id: int) -> dict[str, Any]:
    """کاربر را برمی‌گرداند و اگر نبود فقط با شناسه‌اش می‌سازد (نام خالی می‌ماند)."""
    async with _connect() as conn:
        await conn.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,))
        user = await _fetch_user(conn, user_id)
    assert user is not None
    return user


async def get_user(user_id: int) -> dict[str, Any] | None:
    async with _connect() as conn:
        return await _fetch_user(conn, user_id)


async def update_user(user_id: int, **fields: Any) -> dict[str, Any] | None:
    """به‌روزرسانی فیلدهای مجاز پروفایل و برگرداندن رکورد جدید."""
    unknown = set(fields) - USER_FIELDS
    if unknown:
        raise ValueError(f"فیلد نامعتبر: {', '.join(sorted(unknown))}")
    if not fields:
        return await get_user(user_id)

    columns = ", ".join(f"{column} = ?" for column in fields)
    values = [*fields.values(), user_id]
    async with _connect() as conn:
        await conn.execute(
            f"UPDATE users SET {columns}, updated_at = datetime('now') WHERE user_id = ?",
            values,
        )
        return await _fetch_user(conn, user_id)


async def set_state(user_id: int, state: str) -> None:
    await update_user(user_id, state=state)


async def set_name(user_id: int, name: str) -> dict[str, Any] | None:
    """ثبت نامی که خود کاربر وارد کرده است."""
    async with _connect() as conn:
        await _ensure_user(conn, user_id)
        await conn.execute(
            "UPDATE users SET name = ?, "
            "state = CASE WHEN state = ? THEN ? ELSE state END, "
            "updated_at = datetime('now') WHERE user_id = ?",
            (name, STATE_ASK_NAME, STATE_IDLE, user_id),
        )
        return await _fetch_user(conn, user_id)


async def add_coins(user_id: int, amount: int) -> dict[str, Any] | None:
    """افزودن/کاستن سکه؛ موجودی هرگز منفی نمی‌شود."""
    async with _connect() as conn:
        await _ensure_user(conn, user_id)
        await conn.execute(
            "UPDATE users SET coins = MAX(0, coins + ?), updated_at = datetime('now') "
            "WHERE user_id = ?",
            (amount, user_id),
        )
        return await _fetch_user(conn, user_id)


async def set_subscription_status(user_id: int, status: str) -> None:
    await update_user(user_id, subscription_status=status)


async def set_profile_photo(user_id: int, file_id: str) -> None:
    await update_user(user_id, profile_photo_id=file_id)


async def _add_link(kind: str, source_id: int, target_id: int) -> None:
    if source_id == target_id:
        raise ValueError("کاربر نمی‌تواند با خودش رابطه بسازد.")
    async with _connect() as conn:
        await _ensure_user(conn, source_id)
        await _ensure_user(conn, target_id)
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


async def _link_ids(kind: str, column: str, user_id: int) -> list[int]:
    assert column in {"source_id", "target_id"}
    async with _connect() as conn:
        cursor = await conn.execute(
            f"SELECT {'target_id' if column == 'source_id' else 'source_id'} "
            f"FROM user_links WHERE kind = ? AND {column} = ? ORDER BY created_at DESC",
            (kind, user_id),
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


async def followers(user_id: int) -> list[int]:
    """کسانی که این کاربر را دنبال می‌کنند."""
    return await _link_ids(LINK_FOLLOW, "target_id", user_id)


async def following(user_id: int) -> list[int]:
    """کسانی که این کاربر دنبالشان می‌کند."""
    return await _link_ids(LINK_FOLLOW, "source_id", user_id)


async def likers(user_id: int) -> list[int]:
    """کسانی که این کاربر را لایک کرده‌اند."""
    return await _link_ids(LINK_LIKE, "target_id", user_id)


async def liked_users(user_id: int) -> list[int]:
    """کسانی که این کاربر لایکشان کرده است."""
    return await _link_ids(LINK_LIKE, "source_id", user_id)


async def get_names(user_ids: Sequence[int]) -> dict[int, str | None]:
    """نام چند کاربر را با یک کوئری برمی‌گرداند."""
    ids = list(dict.fromkeys(int(user_id) for user_id in user_ids))
    if not ids:
        return {}
    placeholders = ",".join("?" * len(ids))
    async with _connect() as conn:
        cursor = await conn.execute(
            f"SELECT user_id, name FROM users WHERE user_id IN ({placeholders})", ids
        )
        rows = await cursor.fetchall()
    return {int(row["user_id"]): row["name"] for row in rows}


async def link_counts(user_id: int) -> dict[str, int]:
    async with _connect() as conn:
        cursor = await conn.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM user_links WHERE kind = 'follow' AND target_id = :u) AS followers,
                (SELECT COUNT(*) FROM user_links WHERE kind = 'follow' AND source_id = :u) AS following,
                (SELECT COUNT(*) FROM user_links WHERE kind = 'like'   AND target_id = :u) AS likes_received,
                (SELECT COUNT(*) FROM user_links WHERE kind = 'like'   AND source_id = :u) AS likes_given
            """,
            {"u": user_id},
        )
        row = await cursor.fetchone()
    return dict(row) if row else {"followers": 0, "following": 0, "likes_received": 0, "likes_given": 0}


async def get_profile(user_id: int) -> dict[str, Any] | None:
    """اطلاعات کامل یک کاربر: فیلدهای پروفایل + شمارش‌ها + فهرست شناسه‌ها."""
    user = await get_user(user_id)
    if user is None:
        return None

    profile: dict[str, Any] = dict(user)
    profile.update(await link_counts(user_id))
    profile["follower_ids"] = await followers(user_id)
    profile["following_ids"] = await following(user_id)
    profile["liker_ids"] = await likers(user_id)
    profile["liked_ids"] = await liked_users(user_id)
    return profile
