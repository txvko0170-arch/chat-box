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

بخش «اتصال به فرد ناشناس» و «تنظیمات» فعلاً پیام «به‌زودی» نشان می‌دهند و در قدم‌های بعدی پیاده‌سازی می‌شوند.

## ساختار پروژه

```
bot.py          نقطه ورود؛ انتخاب polling یا webhook
config.py       خواندن و اعتبارسنجی .env
keyboards.py    کیبورد اصلی
handlers/
  start.py      دستور /start
  menu.py       هندلر دکمه‌های منو
```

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
