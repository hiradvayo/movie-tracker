"""Text and inline keyboards for the Movie Assistant bot.

Kept free of network and file code so it can be unit-tested without Telegram.
All user-facing text is Persian; code and identifiers stay in English.
Values from the collection are HTML-escaped before they go into messages.
"""

import html

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

import movie_adapter

# Callback data (Telegram limit: 64 bytes). Movie callbacks use a 12-char key.
CB_MAIN = "menu:main"
CB_COLLECTION = "menu:collection"
CB_SEARCH = "menu:search"
CB_ADD = "menu:add"
CB_FAVORITES = "menu:favorites"
CB_STATS = "menu:stats"
CB_RECOMMEND = "menu:recommend"
CB_SETTINGS = "menu:settings"
CB_CONFIRM_OK = "cf:ok"
CB_CONFIRM_NO = "cf:no"

PAGE_SIZE = 8

WELCOME_TEXT = (
    "سلام! به دستیار فیلم‌های من خوش آمدید 🎬\n"
    "از منوی زیر یک گزینه را انتخاب کنید."
)
MAIN_MENU_TEXT = "منوی اصلی:"
UNKNOWN_TEXT = "این گزینه شناخته نشد. لطفاً از منوی اصلی استفاده کنید."
PLACEHOLDER_TEXT = "این بخش به زودی فعال می‌شود. ⏳"
BACK_LABEL = "🏠 بازگشت به منوی اصلی"
CANCELLED_TEXT = "لغو شد. چیزی تغییر نکرد."
NOTHING_PENDING_TEXT = "کاری برای تایید وجود ندارد."

STATUS_LABELS = {
    "Saw": "✅ دیده شده",
    "Later": "🕒 برای بعد",
    "Dropped": "🚫 رها شده",
}
TYPE_LABELS = {"movie": "فیلم", "series": "سریال", "game": "بازی"}

MENU_ITEMS = [
    (CB_COLLECTION, "🎬 مجموعه من"),
    (CB_SEARCH, "🔍 جستجو"),
    (CB_ADD, "➕ افزودن فیلم"),
    (CB_FAVORITES, "⭐ علاقه‌مندی‌ها"),
    (CB_STATS, "📊 آمار"),
    (CB_RECOMMEND, "🎯 پیشنهاد فیلم"),
    (CB_SETTINGS, "⚙️ تنظیمات"),
]


def main_menu_markup():
    """Two buttons per row."""
    rows = []
    for index in range(0, len(MENU_ITEMS), 2):
        rows.append(
            [InlineKeyboardButton(label, callback_data=data)
             for data, label in MENU_ITEMS[index:index + 2]]
        )
    return InlineKeyboardMarkup(rows)


def back_markup(target=CB_MAIN, label=BACK_LABEL):
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton(label, callback_data=target)]]
    )


def placeholder_text(title):
    return f"<b>{html.escape(title)}</b>\n\n{PLACEHOLDER_TEXT}"


def _shorten(text, limit=40):
    return text if len(text) <= limit else text[: limit - 1] + "…"


def movie_list_markup(movies, page=0, paged=False, back_target=CB_MAIN):
    """One button per movie. When paged, adds previous/next buttons."""
    if paged:
        total_pages = max(1, -(-len(movies) // PAGE_SIZE))
        page = min(max(page, 0), total_pages - 1)
        visible = movies[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]
    else:
        total_pages, page, visible = 1, 0, movies

    rows = []
    for movie in visible:
        label = _shorten(movie.get("Title", ""))
        rows.append([InlineKeyboardButton(
            label, callback_data=f"mv:{movie_key_for(movie)}"
        )])

    if paged and total_pages > 1:
        nav = []
        if page > 0:
            nav.append(InlineKeyboardButton("▶ قبلی", callback_data=f"pg:{page - 1}"))
        if page < total_pages - 1:
            nav.append(InlineKeyboardButton("بعدی ◀", callback_data=f"pg:{page + 1}"))
        rows.append(nav)

    rows.append([InlineKeyboardButton(BACK_LABEL, callback_data=back_target)])
    return InlineKeyboardMarkup(rows)


CB_PICK = "pick:"       # + an IMDb id, for example pick:tt0078748
CB_MORE = "more:"       # + the next page number of search results


def matches_text(query, results, total, first_number=1):
    """A numbered list of the movies OMDb found for a title, best-known first."""
    lines = [
        f"<b>🎞 کدام یک را می‌خواهید؟</b>",
        f"برای «{html.escape(query)}» {total} نتیجه پیدا شد.",
        "",
    ]
    for offset, match in enumerate(results):
        kind = TYPE_LABELS.get(str(match.get("Type", "")).lower(), "")
        details = " • ".join(part for part in (str(match.get("Year", "")), kind) if part)
        lines.append(f"{first_number + offset}. <b>{html.escape(str(match.get('Title', '')))}</b>  {details}")
    lines += ["", "روی شماره‌ی فیلم درست بزنید."]
    return "\n".join(lines)


def matches_markup(results, total, shown, first_number=1, next_page=None):
    """One button per match; a "more results" button while OMDb has more."""
    rows = []
    for offset, match in enumerate(results):
        label = _shorten(f"{first_number + offset}. {match.get('Title', '')} ({match.get('Year', '')})")
        rows.append([InlineKeyboardButton(label, callback_data=CB_PICK + str(match.get("imdbID", "")))])

    if next_page is not None and shown < total:
        rows.append([InlineKeyboardButton("▼ نتایج بیشتر", callback_data=f"{CB_MORE}{next_page}")])

    rows.append([InlineKeyboardButton(BACK_LABEL, callback_data=CB_MAIN)])
    return InlineKeyboardMarkup(rows)


def movie_key_for(movie):
    return movie_adapter.movie_key(movie)


def movie_card_text(movie, heading=None):
    """HTML card with every field the desktop app shows."""
    def value(key):
        text = str(movie.get(key, "")).strip()
        return html.escape(text) if text and text != "N/A" else "—"

    kind = TYPE_LABELS.get(movie.get("Movie_type", ""), value("Movie_type"))
    status = STATUS_LABELS.get(movie.get("status", ""), value("status"))
    favorite = "⭐ بله" if movie.get("Favorite") is True else "☆ خیر"
    lines = [
        f"<b>{html.escape(heading or movie.get('Title', ''))}</b>",
        "",
        f"🎞 نوع: {kind}",
        f"📅 سال: {value('Year')}",
        f"🎭 ژانر: {value('Genre')}",
        f"🎬 کارگردان: {value('Director')}",
        f"⏱ مدت: {value('Runtime')}",
        f"⭐ IMDb: {value('IMDB')}",
        f"🍅 Rotten Tomatoes: {value('Rotten Tomatoes')}",
        f"✏️ امتیاز شخصی: {value('Personal Rating')}",
        f"📌 وضعیت: {status}",
        f"❤️ علاقه‌مندی: {favorite}",
    ]
    if movie.get("Movie_type") == "series":
        lines.insert(
            6,
            f"📺 فصل {value('season')} / قسمت {value('episode')}",
        )
    if str(movie.get("Tags", "")).strip():
        lines.append(f"🏷 برچسب‌ها: {value('Tags')}")
    if str(movie.get("Watched", "")).strip():
        lines.append(f"🗓 تاریخ تماشا: {value('Watched')}")
    return "\n".join(lines)


def detail_markup(movie, back_target=CB_COLLECTION):
    key = movie_key_for(movie)
    favorite_label = "☆ حذف از علاقه‌مندی" if movie.get("Favorite") is True else "⭐ افزودن به علاقه‌مندی"
    rows = [[InlineKeyboardButton(favorite_label, callback_data=f"fav:{key}")]]
    rows.append([
        InlineKeyboardButton(label, callback_data=f"st:{key}:{status}")
        for status, label in STATUS_LABELS.items()
    ])
    rows.append([InlineKeyboardButton("✏️ تغییر امتیاز شخصی", callback_data=f"rt:{key}")])
    rows.append([InlineKeyboardButton("⬅️ بازگشت به فهرست", callback_data=back_target)])
    rows.append([InlineKeyboardButton(BACK_LABEL, callback_data=CB_MAIN)])
    return InlineKeyboardMarkup(rows)


def confirm_markup():
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ تایید", callback_data=CB_CONFIRM_OK),
        InlineKeyboardButton("❌ انصراف", callback_data=CB_CONFIRM_NO),
    ]])


def stats_text(stats, status_counts):
    def number(value, digits=2):
        return "—" if value is None else f"{value:.{digits}f}"

    lines = [
        "<b>📊 آمار مجموعه</b>",
        "",
        f"🎬 کل: {stats['total']}",
        f"🎞 فیلم: {stats['movies']}",
        f"📺 سریال: {stats['series']}",
        f"❤️ علاقه‌مندی: {stats['favorites']}",
        f"⭐ میانگین IMDb: {number(stats['avg_imdb'])}",
        f"✏️ میانگین امتیاز شخصی: {number(stats['avg_personal_rating'], 1)}",
        "",
    ]
    for status, label in STATUS_LABELS.items():
        lines.append(f"{label}: {status_counts.get(status, 0)}")
    return "\n".join(lines)
