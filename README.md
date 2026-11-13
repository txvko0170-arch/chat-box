# chat-box

ربات چت و سرگرمی تلگرام با [aiogram 3](https://docs.aiogram.dev/) — هم روی لپ‌تاپ با **polling** و هم روی VPS با **webhook** اجرا می‌شود، بدون تغییر در کد.

## قابلیت‌های این نسخه

- دستور `/start` برای خوش‌آمدگویی و نمایش منوی اصلی
- کیبورد اصلی با چهار دکمه:
  - 🔗 اتصال به یک فرد ناشناس
  - 📤 اشتراک
  - ⚙️ تنظیمات
  - ❓ راهنما
- پشتیبانی از هر دو حالت polling و webhook با یک متغیر در `.env`

بعد از `/start` ربات کاربر را دو مرحله ثبت‌نام می‌کند: اول اگر جنسیت در دیتابیس ثبت نشده باشد دو دکمهٔ شیشه‌ای «👦 پسر» و «👧 دختر» می‌فرستد، بعد اگر نامی که خودش وارد کرده ثبت نشده باشد از او می‌خواهد اسمش را بنویسد و `state` را `ask-name` می‌گذارد. اسم باید با `/` شروع نشود و حداکثر ۱۰ حرف باشد، وگرنه پیام «اسمی که ارسال کرده قابل قبول نیست» می‌آید و کاربر دوباره اسم می‌فرستد. تا تکمیل این مراحل هیچ پیام دیگری از کاربر پردازش نمی‌شود؛ فقط `/start` همیشه اجرا می‌شود و کاربری که `state` او `chatting` است از بررسی معاف است.

با زدن «اتصال به یک فرد ناشناس» یک پیام با چهار دکمهٔ شیشه‌ای می‌آید: «جست و جوی تصادفی»، «جست و جوی دختر»، «جست و جوی پسر» و «جست و جوی فیلتر شده». انتخاب هر گزینه فعلاً ثبت می‌شود و در قدم بعدی به صف انتظار و جفت‌سازی دو کاربر وصل می‌شود. «تنظیمات» هم فعلاً پیام «به‌زودی» نشان می‌دهد.

## ساختار پروژه

```
bot.py          نقطه ورود؛ انتخاب polling یا webhook
config.py       خواندن و اعتبارسنجی .env
db.py           دیتابیس SQLite کاربران و رابطه‌ها
keyboards.py    کیبورد اصلی
handlers/
  start.py      دستور /start
  menu.py       هندلر دکمه‌های منو
  connect.py    انتخاب نوع اتصال با دکمه‌های شیشه‌ای
  onboarding.py میدل‌ور و هندلرهای ثبت جنسیت و نام
```

## دیتابیس

اطلاعات در یک فایل SQLite ذخیره می‌شود: `data/bot.db` (قابل تغییر با `DB_PATH` در `.env`). این فایل در `.gitignore` است. جدول‌ها هنگام اجرا خودکار ساخته می‌شوند.

**`users`** — هر ردیف یک کاربر، با شناسهٔ عددی تلگرام به‌عنوان کلید اصلی:

| ستون | توضیح |
| --- | --- |
| `user_id` | شناسهٔ عددی تلگرام (کلید اصلی) |
| `name` | نامی که کاربر خودش وارد کرده؛ تا وقتی وارد نکند `NULL` است |
| `registration` | `0` / `1` با مقدار پیش‌فرض `0` (فعلاً فقط ذخیره می‌شود) |
| `gender` | جنسیت: `male` / `female` / `other` |
| `age` | سن |
| `country`, `province`, `city` | کشور، استان، شهر |
| `state` | وضعیت: `idle` / `searching` / `chatting` / `ask-name` |
| `coins` | تعداد سکه |
| `subscription_status` | وضعیت اشتراک: `free` / `premium` |
| `profile_photo_id` | `file_id` عکس پروفایل |
| `created_at`, `updated_at` | زمان ساخت و آخرین تغییر |

**`user_links`** — جدول رابطه، با ستون `kind` برابر `follow` یا `like`:

- کسانی که دنبالش می‌کنند: `kind='follow'` و `target_id` = کاربر
- کسانی که دنبال می‌کند: `kind='follow'` و `source_id` = کاربر
- کسانی که لایکش کرده‌اند: `kind='like'` و `target_id` = کاربر
- کسانی که لایک کرده: `kind='like'` و `source_id` = کاربر

نمونهٔ استفاده:

```python
import db

await db.init_db()                                   # ساخت جدول‌ها
await db.get_or_create_user(123456789)               # ساخت یا خواندن کاربر
await db.set_name(123456789, "سارا")                 # ثبت نامی که خود کاربر گفته
await db.update_user(123456789, age=22, city="شیراز")
await db.follow(123456789, 987654321)                # دنبال کردن
await db.like(123456789, 987654321)                  # لایک کردن
await db.add_coins(123456789, 5)                     # سکه
await db.set_state(123456789, db.STATE_SEARCHING)    # وضعیت

profile = await db.get_profile(123456789)  # پروفایل + شمارش‌ها + فهرست شناسه‌ها
```

`get_profile` علاوه بر فیلدهای `users`، این کلیدها را هم برمی‌گرداند: `followers`، `following`، `likes_received`، `likes_given` (شمارش) و `follower_ids`، `following_ids`، `liker_ids`، `liked_ids` (فهرست شناسه‌های عددی).

جنسیت با دو مقدار `male` (پسر) و `female` (دختر) ذخیره می‌شود. تا زمانی که خالی باشد هر پیام کاربر با درخواست انتخاب جنسیت پاسخ داده می‌شود، و بعد از آن اگر `name` هنوز `NULL` باشد نام خواسته می‌شود (به‌جز `/start` و کاربرانی که `state` آن‌ها `chatting` است). نام تلگرام به‌صورت خودکار در دیتابیس ذخیره نمی‌شود. دیتابیس‌های قدیمی هنگام اجرا خودکار ستون `registration` را می‌گیرند و ستون `name_confirmed` از آن‌ها حذف می‌شود.

هندلر `/start` هر کاربر را به‌صورت خودکار در دیتابیس می‌سازد (بدون نام) و `file_id` عکس پروفایلش را ذخیره می‌کند.

## راه‌اندازی

```bash
python3 -m venv .venv
source .venv/bin/activate        # ویندوز: .venv\Scripts\activate
pip install -r requirements.txt
```

توکن ربات را از [@BotFather](https://t.me/BotFather) بگیرید و در فایل `.env` قرار دهید:

```env
BOT_TOKEN=123456:ABC...
RUN_MODE=polling
```

سپس:

```bash
python bot.py
```

فایل `.env` در `.gitignore` است و در گیت ذخیره نمی‌شود. برای الگو از `.env.example` استفاده کنید.

## اگر خطای اتصال به api.telegram.org داد

خطاهایی مثل `ConnectionRefusedError: [WinError 1225]`، `ClientConnectorError` یا `TelegramNetworkError` یعنی شبکه‌ی شما اجازه‌ی اتصال به Telegram API را نمی‌دهد (در ایران این آدرس فیلتر است). این خطا مربوط به کد ربات نیست. دو راه دارید:

۱. **VPN سیستمی** را روشن کنید و دوباره `python bot.py` را بزنید.

۲. اگر از یک کلاینت پروکسی (مثل v2rayN، Hiddify، Clash) استفاده می‌کنید، پورت SOCKS/HTTP محلی‌اش را در `.env` بگذارید تا فقط ترافیک ربات از آن رد شود:

```env
PROXY_URL=socks5://127.0.0.1:10808
```

مقدار دقیق پورت را از خود برنامه‌ی پروکسی بردارید (SOCKS معمولاً ۱۰۸۰۸ و HTTP معمولاً ۱۰۸۰۹ است). بعد از تغییر `.env` یک‌بار `pip install -r requirements.txt` را هم بزنید، چون پشتیبانی از SOCKS به پکیج `aiohttp-socks` نیاز دارد.

اگر روی VPS خارج از ایران اجرا می‌کنید، `PROXY_URL` را خالی بگذارید.

## اجرا روی VPS با webhook

۱. دامنه‌ای با HTTPS داشته باشید (مثلاً با Nginx و Certbot). تلگرام فقط پورت‌های ۸۰/۴۴۳/۸۸/۸۴۴۳ را برای webhook می‌پذیرد.

۲. `.env` را روی سرور تغییر دهید:

```env
RUN_MODE=webhook
WEBHOOK_BASE_URL=https://bot.example.com
WEBHOOK_PATH=/webhook
WEBHOOK_SECRET=یک-رشته-تصادفی-طولانی
HOST=127.0.0.1
PORT=8080
```

۳. ربات را اجرا کنید. در این حالت خودش وبهوک را با آدرس `https://bot.example.com/webhook` ثبت می‌کند و یک سرور aiohttp روی `HOST:PORT` بالا می‌آورد.

۴. Nginx را به‌عنوان پروکسی جلوی آن بگذارید:

```nginx
server {
    listen 443 ssl;
    server_name bot.example.com;

    ssl_certificate     /etc/letsencrypt/live/bot.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/bot.example.com/privkey.pem;

    location /webhook {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

۵. برای اجرای دائمی یک یونیت systemd بسازید (`/etc/systemd/system/chat-box.service`):

```ini
[Unit]
Description=chat-box telegram bot
After=network.target

[Service]
WorkingDirectory=/opt/chat-box
ExecStart=/opt/chat-box/.venv/bin/python bot.py
Restart=always
User=www-data

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable --now chat-box
sudo journalctl -u chat-box -f
```

> اگر بعداً به polling برگشتید، هنگام شروع ربات وبهوک حذف می‌شود؛ نیازی به پاک‌کردن دستی نیست.

## نکات امنیتی

- توکن ربات را در هیچ چت، اسکرین‌شات یا مخزنی قرار ندهید. اگر لو رفت، در BotFather با `/revoke` توکن را باطل کنید.
- `WEBHOOK_SECRET` را تنظیم کنید تا فقط درخواست‌های تلگرام پذیرفته شوند.
- `HOST` را روی سرور `127.0.0.1` بگذارید تا پورت ربات از بیرون قابل دسترسی نباشد و فقط Nginx به آن وصل شود.
