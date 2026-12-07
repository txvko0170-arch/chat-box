"""کیبوردهای ربات"""

from __future__ import annotations

from collections.abc import Sequence

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

BTN_CONNECT = "🔗 اتصال به یک فرد ناشناس"
BTN_SHARE = "📤 اشتراک"
BTN_SETTINGS = "⚙️ تنظیمات"
BTN_HELP = "❓ راهنما"

CB_TARGET_RANDOM = "connect:random"
CB_TARGET_GIRL = "connect:girl"
CB_TARGET_BOY = "connect:boy"
CB_TARGET_FILTERED = "connect:filtered"

CB_GENDER_MALE = "gender:male"
CB_GENDER_FEMALE = "gender:female"

BTN_SETTINGS_FOLLOWERS = "👥 دنبال‌کننده‌ها"
BTN_SETTINGS_FOLLOWING = "➡️ دنبال‌شده‌ها"
BTN_SETTINGS_LIKES = "❤️ لایک‌ها"
BTN_SETTINGS_EDIT = "✏️ تغییر پروفایل"
BTN_SETTINGS_BACK = "🔙 بازگشت به منو"

BTN_EDIT_NAME = "✏️ تغییر نام"
BTN_EDIT_AGE = "🎂 تغییر سن"
BTN_EDIT_PROVINCE = "🗺 تغییر استان"
BTN_EDIT_CITY = "🏙 تغییر شهر"
BTN_EDIT_BACK = "🔙 بازگشت به تنظیمات"

BTN_ADMIN_BACK = "🔙 خروج از پنل ادمین"
BTN_ADMIN_BAN = "🚫 بن کردن کاربر"
BTN_ADMIN_UNBAN = "✅ رفع بن کاربر"
BTN_ADMIN_COINS = "🪙 مدیریت سکه"
BTN_ADMIN_SUB = "💎 تغییر اشتراک"
BTN_ADMIN_INFO = "👤 اطلاعات کاربر"
BTN_ADMIN_STATS = "📊 آمار ربات"

CB_ADMIN_BAN_PREFIX = "aban:"

BAN_DURATIONS = {
    "1h": "۱ ساعت",
    "1d": "۱ روز",
    "7d": "۷ روز",
    "30d": "۳۰ روز",
    "perm": "همیشگی",
}


def admin_ban_duration_keyboard(telegram_id: int) -> InlineKeyboardMarkup:
    """مدت بن برای یک کاربر."""
    buttons = [
        InlineKeyboardButton(
            text=label, callback_data=f"{CB_ADMIN_BAN_PREFIX}{telegram_id}:{code}"
        )
        for code, label in BAN_DURATIONS.items()
    ]
    rows = [buttons[index : index + 2] for index in range(0, len(buttons), 2)]
    return InlineKeyboardMarkup(inline_keyboard=rows)

BTN_CHAT_PROFILE = "👤 مشاهده پروفایل"
BTN_END_CHAT = "🔌 قطع چت"

CB_CHAT_END_CONFIRM = "chat:end"
CB_CHAT_END_CANCEL = "chat:stay"

CB_SEARCH_CANCEL = "search:cancel"
CB_SEARCH_RETRY = "search:retry"


def chat_keyboard() -> ReplyKeyboardMarkup:
    """کیبورد وقتی کاربر در چت ناشناس است."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_CHAT_PROFILE), KeyboardButton(text=BTN_END_CHAT)],
        ],
        resize_keyboard=True,
        input_field_placeholder="پیامت را بنویس…",
    )


def admin_keyboard() -> ReplyKeyboardMarkup:
    """کیبورد بخش مخفی ادمین."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_ADMIN_BAN), KeyboardButton(text=BTN_ADMIN_UNBAN)],
            [KeyboardButton(text=BTN_ADMIN_COINS), KeyboardButton(text=BTN_ADMIN_SUB)],
            [KeyboardButton(text=BTN_ADMIN_INFO), KeyboardButton(text=BTN_ADMIN_STATS)],
            [KeyboardButton(text=BTN_ADMIN_BACK)],
        ],
        resize_keyboard=True,
        input_field_placeholder="یک گزینه را انتخاب کنید…",
    )


def searching_keyboard() -> InlineKeyboardMarkup:
    """دکمهٔ لغو جست‌وجو وقتی کاربر در صف است."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="❌ لغو جست و جو", callback_data=CB_SEARCH_CANCEL)]
        ]
    )


def search_timeout_keyboard(filter_label: str) -> InlineKeyboardMarkup:
    """جست‌وجوی دوباره با همان فیلتری که قبلاً انتخاب شده بود."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"🔁 جست و جوی دوباره ({filter_label})",
                    callback_data=CB_SEARCH_RETRY,
                )
            ]
        ]
    )


def end_chat_confirm_keyboard() -> InlineKeyboardMarkup:
    """تأیید قطع چت."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ بله، قطع کن", callback_data=CB_CHAT_END_CONFIRM),
                InlineKeyboardButton(text="❌ نه، ادامه بدهم", callback_data=CB_CHAT_END_CANCEL),
            ]
        ]
    )


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    """کیبورد اصلی که همیشه پایین صفحه نمایش داده می‌شود."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_CONNECT)],
            [KeyboardButton(text=BTN_SHARE), KeyboardButton(text=BTN_SETTINGS)],
            [KeyboardButton(text=BTN_HELP)],
        ],
        resize_keyboard=True,
        input_field_placeholder="یک گزینه را انتخاب کنید…",
    )


def gender_keyboard() -> InlineKeyboardMarkup:
    """دو دکمهٔ شیشه‌ای برای تعیین جنسیت."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="👦 پسر", callback_data=CB_GENDER_MALE),
                InlineKeyboardButton(text="👧 دختر", callback_data=CB_GENDER_FEMALE),
            ]
        ]
    )


def settings_menu_keyboard() -> ReplyKeyboardMarkup:
    """منوی تنظیمات با دکمه‌های پایین صفحه."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text=BTN_SETTINGS_FOLLOWERS),
                KeyboardButton(text=BTN_SETTINGS_FOLLOWING),
            ],
            [KeyboardButton(text=BTN_SETTINGS_LIKES), KeyboardButton(text=BTN_SETTINGS_EDIT)],
            [KeyboardButton(text=BTN_SETTINGS_BACK)],
        ],
        resize_keyboard=True,
        input_field_placeholder="یک گزینه را انتخاب کنید…",
    )


# ۳۱ استان ایران؛ ترتیب آن با اندیس داخل callback_data یکی است.
IRAN_PROVINCES = [
    "آذربایجان شرقی",
    "آذربایجان غربی",
    "اردبیل",
    "اصفهان",
    "البرز",
    "ایلام",
    "بوشهر",
    "تهران",
    "چهارمحال و بختیاری",
    "خراسان جنوبی",
    "خراسان رضوی",
    "خراسان شمالی",
    "خوزستان",
    "زنجان",
    "سمنان",
    "سیستان و بلوچستان",
    "فارس",
    "قزوین",
    "قم",
    "کردستان",
    "کرمان",
    "کرمانشاه",
    "کهگیلویه و بویراحمد",
    "گلستان",
    "گیلان",
    "لرستان",
    "مازندران",
    "مرکزی",
    "هرمزگان",
    "همدان",
    "یزد",
]

# شهرهای اصلی هر استان؛ کلید آن دقیقاً نام استان در IRAN_PROVINCES است.
IRAN_CITIES: dict[str, list[str]] = {
    "آذربایجان شرقی": ["تبریز", "مراغه", "مرند", "اهر", "میانه", "بناب", "سراب", "شبستر", "آذرشهر", "اسکو", "بستان‌آباد", "هریس", "ملکان", "عجب‌شیر"],
    "آذربایجان غربی": ["ارومیه", "خوی", "میاندوآب", "مهاباد", "بوکان", "سلماس", "نقده", "پیرانشهر", "ماکو", "سردشت", "شاهیندژ", "تکاب", "اشنویه", "چالدران"],
    "اردبیل": ["اردبیل", "پارس‌آباد", "مشگین‌شهر", "خلخال", "گرمی", "بیله‌سوار", "نمین", "نیر", "کوثر", "اصلاندوز"],
    "اصفهان": ["اصفهان", "کاشان", "خمینی‌شهر", "نجف‌آباد", "شاهین‌شهر", "شهرضا", "فولادشهر", "مبارکه", "آران و بیدگل", "گلپایگان", "خوانسار", "نطنز", "سمیرم", "اردستان", "فلاورجان"],
    "البرز": ["کرج", "فردیس", "کمال‌شهر", "محمدشهر", "هشتگرد", "نظرآباد", "اشتهارد", "طالقان", "چهارباغ", "گرمدره"],
    "ایلام": ["ایلام", "ایوان", "دهلران", "آبدانان", "مهران", "دره‌شهر", "سرابله", "ارکواز", "بدره", "ملکشاهی"],
    "بوشهر": ["بوشهر", "برازجان", "گناوه", "دیلم", "کنگان", "جم", "خورموج", "دیر", "عسلویه", "اهرم", "بندر ریگ"],
    "تهران": ["تهران", "اسلامشهر", "شهریار", "قدس", "ملارد", "ورامین", "پاکدشت", "قرچک", "پیشوا", "رباط‌کریم", "پردیس", "دماوند", "فیروزکوه", "لواسان"],
    "چهارمحال و بختیاری": ["شهرکرد", "بروجن", "فارسان", "سامان", "فرخ‌شهر", "لردگان", "اردل", "هفشجان", "باباحیدر", "جونقان", "بلداجی"],
    "خراسان جنوبی": ["بیرجند", "قائن", "فردوس", "طبس", "نهبندان", "سربیشه", "بشرویه", "خوسف", "مود", "حاجی‌آباد"],
    "خراسان رضوی": ["مشهد", "نیشابور", "سبزوار", "تربت‌حیدریه", "قوچان", "کاشمر", "گناباد", "چناران", "درگز", "سرخس", "فریمان", "تربت‌جام", "خواف", "بردسکن", "طرقبه", "شاندیز"],
    "خراسان شمالی": ["بجنورد", "شیروان", "اسفراین", "آشخانه", "گرمه", "جاجرم", "فاروج", "راز", "صفی‌آباد"],
    "خوزستان": ["اهواز", "آبادان", "خرمشهر", "دزفول", "اندیمشک", "بهبهان", "ماهشهر", "شوشتر", "مسجدسلیمان", "ایذه", "شوش", "رامهرمز", "امیدیه", "هندیجان", "باغملک", "هویزه", "سوسنگرد"],
    "زنجان": ["زنجان", "ابهر", "خرمدره", "قیدار", "هیدج", "صایین‌قلعه", "آب‌بر", "ماهنشان", "زرین‌آباد", "گرماب"],
    "سمنان": ["سمنان", "شاهرود", "دامغان", "گرمسار", "مهدی‌شهر", "بسطام", "میامی", "آرادان", "مجن", "بیارجمند"],
    "سیستان و بلوچستان": ["زاهدان", "زابل", "ایرانشهر", "چابهار", "سراوان", "خاش", "نیک‌شهر", "کنارک", "سرباز", "زهک", "بمپور"],
    "فارس": ["شیراز", "مرودشت", "کازرون", "جهرم", "فسا", "داراب", "لار", "آباده", "صفاشهر", "نی‌ریز", "اقلید", "فیروزآباد", "استهبان", "سروستان", "لامرد", "مهر", "نورآباد ممسنی"],
    "قزوین": ["قزوین", "تاکستان", "آبیک", "البرز", "بوئین‌زهرا", "محمدیه", "الوند", "شال", "آوج", "ضیاءآباد"],
    "قم": ["قم", "پردیسان", "سلفچگان", "دستجرد", "کهک", "قنوات"],
    "کردستان": ["سنندج", "سقز", "مریوان", "بانه", "قروه", "بیجار", "دیواندره", "کامیاران", "سروآباد", "دهگلان"],
    "کرمان": ["کرمان", "سیرجان", "رفسنجان", "جیرفت", "بم", "زرند", "کهنوج", "بردسیر", "شهربابک", "بافت", "رابر", "انار", "راور"],
    "کرمانشاه": ["کرمانشاه", "اسلام‌آباد غرب", "هرسین", "کنگاور", "جوانرود", "سنقر", "پاوه", "صحنه", "قصر شیرین", "سرپل ذهاب", "گیلانغرب", "روانسر"],
    "کهگیلویه و بویراحمد": ["یاسوج", "دوگنبدان", "دهدشت", "لیکک", "سی‌سخت", "چرام", "باشت", "مارگون"],
    "گلستان": ["گرگان", "گنبد کاووس", "علی‌آباد کتول", "بندر ترکمن", "آق‌قلا", "آزادشهر", "کردکوی", "مینودشت", "گمیشان", "بندر گز", "رامیان", "کلاله", "مراوه‌تپه"],
    "گیلان": ["رشت", "بندر انزلی", "لاهیجان", "لنگرود", "آستارا", "تالش", "رودسر", "فومن", "صومعه‌سرا", "آستانه اشرفیه", "هشتپر", "ماسال", "سیاهکل", "شفت", "رضوانشهر"],
    "لرستان": ["خرم‌آباد", "بروجرد", "دورود", "الیگودرز", "کوهدشت", "نورآباد", "پل‌دختر", "ازنا", "الشتر", "سپیددشت"],
    "مازندران": ["ساری", "بابل", "آمل", "قائم‌شهر", "بهشهر", "چالوس", "نوشهر", "تنکابن", "رامسر", "نور", "بابلسر", "فریدون‌کنار", "محمودآباد", "جویبار", "نکا", "زیرآب"],
    "مرکزی": ["اراک", "ساوه", "خمین", "محلات", "دلیجان", "شازند", "آشتیان", "تفرش", "زرندیه", "فرمهین"],
    "هرمزگان": ["بندرعباس", "قشم", "میناب", "بندر لنگه", "رودان", "بستک", "پارسیان", "حاجی‌آباد", "کیش", "بندر خمیر", "ابوموسی"],
    "همدان": ["همدان", "ملایر", "نهاوند", "تویسرکان", "اسدآباد", "بهار", "کبودراهنگ", "رزن", "فامنین", "لالجین", "گل‌تپه"],
    "یزد": ["یزد", "میبد", "اردکان", "بافق", "مهریز", "ابرکوه", "خاتم", "تفت", "بهاباد", "مروست"],
}

CB_PROVINCE_PREFIX = "province:"
CB_CITY_PREFIX = "city:"

CB_FILTER_AGE = "filter:age"
CB_FILTER_PROVINCE = "filter:province"
CB_FILTER_CITY = "filter:city"
CB_FILTER_STATUS = "filter:status"
CB_FILTER_LIST = "filter:list"
CB_FILTER_PROVINCE_PREFIX = "fprov:"
CB_FILTER_CITY_PREFIX = "fcity:"
# تایید و برداشتن فیلتر استان و شهر (چندانتخابی).
CB_FILTER_PROVINCE_DONE = "fprovdone"
CB_FILTER_PROVINCE_CLEAR = "fprovclear"
CB_FILTER_CITY_DONE = "fcitydone"
CB_FILTER_CITY_CLEAR = "fcityclear"
CB_FILTER_STATUS_PREFIX = "fstatus:"
CB_FILTER_NEXT_PREFIX = "fnext:"


def filter_menu_keyboard() -> InlineKeyboardMarkup:
    """منوی جست‌وجوی فیلتر شده."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🎂 بازه سنی", callback_data=CB_FILTER_AGE),
                InlineKeyboardButton(text="🗺 استان", callback_data=CB_FILTER_PROVINCE),
            ],
            [
                InlineKeyboardButton(text="🏙 شهر", callback_data=CB_FILTER_CITY),
                InlineKeyboardButton(text="💬 وضعیت چت", callback_data=CB_FILTER_STATUS),
            ],
            [
                InlineKeyboardButton(
                    text="👥 دیدن لیست کاربران", callback_data=CB_FILTER_LIST
                )
            ],
        ]
    )


def filter_provinces_keyboard(selected: Sequence[str] = ()) -> InlineKeyboardMarkup:
    """انتخاب چندانتخابی استان برای فیلتر (دو ستون).

    هر استانی که در ``selected`` باشد یک ✅ جلوی اسمش می‌گیرد و بالای لیست
    دو دکمهٔ «تایید» و «همهٔ استان‌ها» هست.
    """
    rows = [
        [
            InlineKeyboardButton(text="✅ تایید", callback_data=CB_FILTER_PROVINCE_DONE),
            InlineKeyboardButton(
                text="🌐 همهٔ استان‌ها", callback_data=CB_FILTER_PROVINCE_CLEAR
            ),
        ]
    ]
    buttons = [
        InlineKeyboardButton(
            text=("✅ " if name in selected else "") + name,
            callback_data=f"{CB_FILTER_PROVINCE_PREFIX}{index}",
        )
        for index, name in enumerate(IRAN_PROVINCES)
    ]
    rows.extend(buttons[index : index + 2] for index in range(0, len(buttons), 2))
    return InlineKeyboardMarkup(inline_keyboard=rows)


def filter_cities_keyboard(
    provinces: Sequence[str], selected: Sequence[str] = ()
) -> InlineKeyboardMarkup | None:
    """انتخاب چندانتخابی شهر برای فیلتر (دو ستون).

    شهرهای همهٔ استان‌های انتخاب‌شده پشت سر هم می‌آیند و اگر بیش از یک استان
    انتخاب شده باشد، نام استان هم کنار شهر نوشته می‌شود تا دو شهر هم‌نام از
    دو استان با هم قاطی نشوند.
    """
    if not provinces:
        return None

    rows = [
        [
            InlineKeyboardButton(text="✅ تایید", callback_data=CB_FILTER_CITY_DONE),
            InlineKeyboardButton(
                text="🌐 همهٔ شهرها", callback_data=CB_FILTER_CITY_CLEAR
            ),
        ]
    ]
    multiple = len(provinces) > 1
    found = False
    for province in provinces:
        cities = IRAN_CITIES.get(province)
        if not cities:
            continue
        found = True
        province_index = IRAN_PROVINCES.index(province)
        buttons = [
            InlineKeyboardButton(
                text=("✅ " if name in selected else "")
                + (f"{name} · {province}" if multiple else name),
                callback_data=f"{CB_FILTER_CITY_PREFIX}{province_index}:{index}",
            )
            for index, name in enumerate(cities)
        ]
        rows.extend(buttons[index : index + 2] for index in range(0, len(buttons), 2))

    if not found:
        return None
    return InlineKeyboardMarkup(inline_keyboard=rows)


def filter_status_keyboard() -> InlineKeyboardMarkup:
    """وضعیت چت: همه یا فقط کاربران بدون چت."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🟢 آنلاین‌های بدون چت",
                    callback_data=f"{CB_FILTER_STATUS_PREFIX}free",
                )
            ],
            [
                InlineKeyboardButton(
                    text="🌐 همهٔ آنلاین‌ها",
                    callback_data=f"{CB_FILTER_STATUS_PREFIX}any",
                )
            ],
        ]
    )


# متن پیش‌فرض کادر جست‌وجوی اینلاین؛ محتوایش مهم نیست، فقط باید خالی نباشد.
INLINE_SEARCH_QUERY = "testsh"


def filter_list_keyboard(offset: int, has_more: bool) -> InlineKeyboardMarkup:
    """دکمه‌های زیر لیست کاربران: صفحهٔ بعد و لیست کشویی."""
    rows = []
    if has_more:
        rows.append(
            [
                InlineKeyboardButton(
                    text="➡️ ۱۰ نفر بعدی",
                    callback_data=f"{CB_FILTER_NEXT_PREFIX}{offset}",
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(
                text="📋 نمایش لیست کشویی",
                # کوئری باید خالی نباشد، وگرنه بعضی کلاینت‌ها اصلاً
                # inline_query نمی‌فرستند و لیست باز نمی‌شود.
                switch_inline_query_current_chat=INLINE_SEARCH_QUERY,
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)

CB_USER_ACTION_PREFIX = "user:"

CB_CHAT_REQUEST_PREFIX = "chatreq:"
CB_CHAT_REQUEST_ACCEPT_PREFIX = "chatyes:"
CB_CHAT_REQUEST_REJECT_PREFIX = "chatno:"


def chat_request_keyboard(sender_id: int) -> InlineKeyboardMarkup:
    """قبول یا رد درخواست چت یک کاربر."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ قبول", callback_data=f"{CB_CHAT_REQUEST_ACCEPT_PREFIX}{sender_id}"
                ),
                InlineKeyboardButton(
                    text="❌ رد", callback_data=f"{CB_CHAT_REQUEST_REJECT_PREFIX}{sender_id}"
                ),
            ]
        ]
    )


def provinces_keyboard() -> InlineKeyboardMarkup:
    """دکمه‌های شیشه‌ای همهٔ استان‌های ایران (دو ستون)."""
    buttons = [
        InlineKeyboardButton(text=name, callback_data=f"{CB_PROVINCE_PREFIX}{index}")
        for index, name in enumerate(IRAN_PROVINCES)
    ]
    rows = [buttons[index : index + 2] for index in range(0, len(buttons), 2)]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def cities_keyboard(province: str) -> InlineKeyboardMarkup | None:
    """دکمه‌های شیشه‌ای شهرهای یک استان (دو ستون)."""
    cities = IRAN_CITIES.get(province)
    if not cities:
        return None

    province_index = IRAN_PROVINCES.index(province)
    buttons = [
        InlineKeyboardButton(
            text=name, callback_data=f"{CB_CITY_PREFIX}{province_index}:{index}"
        )
        for index, name in enumerate(cities)
    ]
    rows = [buttons[index : index + 2] for index in range(0, len(buttons), 2)]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def profile_actions_keyboard(
    telegram_id: int, is_following: bool, is_liking: bool, is_blocked: bool
) -> InlineKeyboardMarkup:
    """دکمه‌های تعامل با پروفایل یک کاربر دیگر."""
    prefix = f"{CB_USER_ACTION_PREFIX}{telegram_id}"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="💬 درخواست چت",
                    callback_data=f"{CB_CHAT_REQUEST_PREFIX}{telegram_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="✅ آنفالو" if is_following else "➕ فالو",
                    callback_data=f"{prefix}:unfollow" if is_following else f"{prefix}:follow",
                ),
                InlineKeyboardButton(
                    text="💔 آنلایک" if is_liking else "❤️ لایک",
                    callback_data=f"{prefix}:unlike" if is_liking else f"{prefix}:like",
                ),
            ],
            [
                InlineKeyboardButton(text="✉️ پیام دایرکت", callback_data=f"{prefix}:dm"),
                InlineKeyboardButton(
                    text="✅ آنبلاک" if is_blocked else "🚫 بلاک",
                    callback_data=f"{prefix}:unblock" if is_blocked else f"{prefix}:block",
                ),
            ],
        ]
    )


def edit_profile_keyboard() -> ReplyKeyboardMarkup:
    """منوی تغییر پروفایل."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_EDIT_NAME), KeyboardButton(text=BTN_EDIT_AGE)],
            [KeyboardButton(text=BTN_EDIT_PROVINCE), KeyboardButton(text=BTN_EDIT_CITY)],
            [KeyboardButton(text=BTN_EDIT_BACK)],
        ],
        resize_keyboard=True,
        input_field_placeholder="یک گزینه را انتخاب کنید…",
    )


def connect_target_keyboard() -> InlineKeyboardMarkup:
    """انتخاب نوع فردی که کاربر می‌خواهد به آن وصل شود."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🎲 جست و جوی تصادفی", callback_data=CB_TARGET_RANDOM)],
            [InlineKeyboardButton(text="👧 جست و جوی دختر", callback_data=CB_TARGET_GIRL)],
            [InlineKeyboardButton(text="👦 جست و جوی پسر", callback_data=CB_TARGET_BOY)],
            [InlineKeyboardButton(text="🔍 جست و جوی فیلتر شده", callback_data=CB_TARGET_FILTERED)],
        ]
    )
