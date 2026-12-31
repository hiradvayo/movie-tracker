"""Movie Assistant Telegram bot.

Run from the Movie Tracker folder:
    $env:TELEGRAM_BOT_TOKEN="<your token>"   (Windows PowerShell)
    $env:MOVIE_TRACKER_PROFILE="Alice"       (which profile's movies to use)
    py bot.py

The token is read only from the environment. It is never written to a file
or printed.

Which movies the bot uses: the profile named in MOVIE_TRACKER_PROFILE; if you
have just one profile, that one; if you have several and none is named, the
bot stops and tells you. MOVIE_TRACKER_DIR can point at an exact folder, and
with no profiles at all it uses the movies.json next to the bot, as before.

Writes (add a movie, change favorite/status/rating) only happen after you
confirm, and only while the desktop Movie Tracker is closed. See store.py.
"""

import asyncio
import logging
import os
import re
import sys

from telegram import InputMediaPhoto, Update
from telegram.constants import ParseMode
from telegram.error import BadRequest, TelegramError
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

import menus
import movie_adapter
import poster
import profiles
import store
from api import fetch_movie_by_id, fetch_movie_data, search_movies

TOKEN_ENV_VAR = "TELEGRAM_BOT_TOKEN"
FOLDER_ENV_VAR = "MOVIE_TRACKER_DIR"
PROFILE_ENV_VAR = "MOVIE_TRACKER_PROFILE"


def resolve_movies_dir():
    """Choose the folder whose movies.json the bot uses.

    Returns (folder, problem). `problem` is a message when the choice is
    ambiguous, for example several profiles and none selected.

    Order: MOVIE_TRACKER_DIR (an exact folder), then the profile named in
    MOVIE_TRACKER_PROFILE, then the only profile if there is just one, and
    finally the folder next to the bot (the old single-collection layout).
    """
    here = os.path.dirname(os.path.abspath(__file__))

    explicit = os.environ.get(FOLDER_ENV_VAR)
    if explicit:
        return explicit, ""

    known = profiles.list_profiles()
    names = ", ".join(person["name"] for person in known)
    wanted = os.environ.get(PROFILE_ENV_VAR, "").strip()

    if wanted:
        folder = profiles.profile_folder(wanted)
        if folder:
            return folder, ""
        return here, f"There is no profile named '{wanted}'. Profiles: {names or 'none yet'}."

    if len(known) == 1:
        return known[0]["folder"], ""

    if len(known) > 1:
        return here, (
            f"Several profiles exist ({names}). "
            f"Set {PROFILE_ENV_VAR} to the one this bot should use."
        )

    return here, ""


MOVIES_DIR, FOLDER_PROBLEM = resolve_movies_dir()

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=logging.INFO,
)
# httpx logs every request URL at INFO, and the URL contains the bot token.
# Keep it at WARNING so the token is never written to the terminal.
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger("movie_assistant")

HTML = ParseMode.HTML
MENU_KEYWORDS = {"منو", "/menu"}


# ---------------------------------------------------------------- helpers

async def send(context, chat_id, text, markup=None, photo_path=None):
    """Send a text message, or a photo with the text as caption."""
    if photo_path:
        try:
            with open(photo_path, "rb") as photo:
                await context.bot.send_photo(
                    chat_id,
                    photo=photo,
                    caption=text[:1024],
                    parse_mode=HTML,
                    reply_markup=markup,
                )
                return
        except (OSError, TelegramError) as error:
            logger.warning("Could not send poster %s: %s", photo_path, error)
    await context.bot.send_message(
        chat_id, text, parse_mode=HTML, reply_markup=markup
    )


async def show(query, context, text, markup, photo_path=None):
    """Replace the message a button was pressed on.

    Plain text messages are edited in place. Photo messages cannot become
    text, so they are deleted and a new message is sent.
    """
    message = query.message
    if message is not None and not message.photo and photo_path is None:
        try:
            await query.edit_message_text(text, reply_markup=markup, parse_mode=HTML)
            return
        except BadRequest as error:
            if "not modified" in str(error).lower():
                return
            raise
    if message is not None:
        try:
            await message.delete()
        except TelegramError:
            pass
    chat_id = message.chat_id if message is not None else query.from_user.id
    await send(context, chat_id, text, markup, photo_path)


def load_movies():
    return movie_adapter.load_collection(MOVIES_DIR)


def poster_file(movie):
    return movie_adapter.poster_path(MOVIES_DIR, movie)


def movie_from_omdb(data, poster_value):
    """Build a new entry with the same fields the desktop app saves."""
    rotten = ""
    for rating in data.get("Ratings") or []:
        if rating.get("Source") == "Rotten Tomatoes":
            rotten = str(rating.get("Value", "")).replace("%", "").strip()
            break
    imdb = data.get("imdbRating", "")
    year_match = re.search(r"\d{4}", str(data.get("Year", "")))
    return {
        "Title": data.get("Title", ""),
        "Movie_type": "series" if data.get("Type") == "series" else "movie",
        "IMDB": "" if imdb == "N/A" else imdb,
        "Rotten Tomatoes": rotten,
        "Personal Rating": "0.0",
        "Genre": data.get("Genre", ""),
        # Series can come back as "2015–2019"; the desktop app stores one year.
        "Year": year_match.group() if year_match else "",
        "status": "Later",
        "Runtime": data.get("Runtime", ""),
        "Director": data.get("Director", ""),
        "Favorite": False,
        "Poster": poster_value,
        "season": "",
        "episode": "",
        "Watched": "",
        "Tags": "",
    }


OMDB_ERRORS = {
    "NO_INTERNET": "اینترنت در دسترس نیست.",
    "TIMEOUT": "سرور OMDb پاسخ نداد.",
    "ERROR": "خطا در دریافت اطلاعات فیلم.",
    "TOO_MANY": "نتایج خیلی زیاد است. بخش بیشتری از نام را بنویسید.",
}


# ---------------------------------------------------------------- screens

async def show_main(query, context):
    await show(query, context, menus.MAIN_MENU_TEXT, menus.main_menu_markup())


async def show_collection(query, context, page=0):
    movies = load_movies()
    if not movies:
        await show(query, context, "مجموعه شما خالی است.", menus.back_markup())
        return
    markup = menus.movie_list_markup(movies, page=page, paged=True)
    await show(query, context, f"<b>🎬 مجموعه من</b> ({len(movies)} مورد)", markup)


async def show_favorites(query, context):
    favorites = movie_adapter.favorites(load_movies())
    if not favorites:
        await show(query, context, "هنوز فیلمی را به علاقه‌مندی‌ها اضافه نکرده‌اید.", menus.back_markup())
        return
    markup = menus.movie_list_markup(favorites, back_target=menus.CB_MAIN)
    await show(query, context, f"<b>⭐ علاقه‌مندی‌ها</b> ({len(favorites)} مورد)", markup)


async def show_stats(query, context):
    movies = load_movies()
    stats = movie_adapter.summary(movies)
    counts = {}
    for movie in movies:
        counts[movie.get("status", "")] = counts.get(movie.get("status", ""), 0) + 1
    await show(query, context, menus.stats_text(stats, counts), menus.back_markup())


async def show_recommendations(query, context):
    picks = movie_adapter.recommend(load_movies())
    if not picks:
        await show(
            query, context,
            "فیلمی با وضعیت «برای بعد» پیدا نشد.",
            menus.back_markup(),
        )
        return
    markup = menus.movie_list_markup(picks, back_target=menus.CB_MAIN)
    await show(query, context, "<b>🎯 پیشنهادهای شما</b>", markup)


async def show_detail(query, context, key):
    movies = load_movies()
    movie = movie_adapter.find_by_key(movies, key)
    if movie is None:
        await show(query, context, "این فیلم دیگر در مجموعه نیست.", menus.back_markup())
        return
    await show(
        query, context,
        menus.movie_card_text(movie),
        menus.detail_markup(movie),
        photo_path=poster_file(movie),
    )


async def do_search(context, chat_id, text):
    movies = load_movies()
    results = movie_adapter.search(movies, text)
    if not results:
        await send(context, chat_id, f"موردی برای «{text}» پیدا نشد.", menus.back_markup())
        return
    markup = menus.movie_list_markup(results, back_target=menus.CB_MAIN)
    await send(context, chat_id, f"<b>🔍 نتایج جستجو</b> ({len(results)} مورد)", markup)


async def start_add(context, chat_id, name):
    """Search OMDb for the title. One match goes straight to a preview; several show a
    numbered list with posters to choose from. Nothing is saved until the person confirms."""
    name = name.strip()
    if not name:
        await send(context, chat_id, "نام فیلم یا سریال را بفرستید.", menus.back_markup())
        return

    found = await asyncio.to_thread(search_movies, name, 1)
    if isinstance(found, str):
        await send(context, chat_id, OMDB_ERRORS.get(found, "خطا در دریافت اطلاعات."), menus.back_markup())
        return
    if found is None:
        await send(context, chat_id, f"فیلمی با نام «{name}» پیدا نشد.", menus.back_markup())
        return

    results = found["results"]
    if len(results) == 1:
        return await preview_add(context, chat_id, results[0]["imdbID"])

    context.user_data["matches"] = {"query": name, "page": 1, "total": found["total"], "shown": len(results)}
    await send_matches(context, chat_id, name, results, found["total"], first_number=1, shown=len(results), next_page=2)


async def send_matches(context, chat_id, query, results, total, first_number, shown, next_page):
    """A photo album of the posters (when OMDb has them), then the numbered list with buttons."""
    photos = [
        InputMediaPhoto(media=match["Poster"], caption=f"{first_number + index}. {match.get('Title', '')} ({match.get('Year', '')})"[:200])
        for index, match in enumerate(results)
        if str(match.get("Poster", "")).startswith("http")
    ]
    try:
        for start in range(0, len(photos), 10):          # an album holds at most 10
            album = photos[start:start + 10]
            if len(album) >= 2:
                await context.bot.send_media_group(chat_id, album)
            else:
                await context.bot.send_photo(chat_id, album[0].media, caption=album[0].caption)
    except TelegramError as error:
        logger.warning("Could not send the poster album: %s", error)    # the list below still works

    await send(
        context, chat_id,
        menus.matches_text(query, results, total, first_number),
        menus.matches_markup(results, total, shown, first_number, next_page),
    )


async def more_matches(context, chat_id, page):
    state = context.user_data.get("matches")
    if not state:
        return await send(context, chat_id, "این جستجو منقضی شده. دوباره نام فیلم را بفرستید.", menus.back_markup())

    found = await asyncio.to_thread(search_movies, state["query"], page)
    if isinstance(found, str) or not found:
        return await send(context, chat_id, OMDB_ERRORS.get(found, "نتیجه‌ی بیشتری پیدا نشد."), menus.back_markup())

    first_number = state["shown"] + 1
    state["page"], state["shown"] = page, state["shown"] + len(found["results"])
    await send_matches(context, chat_id, state["query"], found["results"], found["total"],
                       first_number, state["shown"], page + 1)


async def preview_add(context, chat_id, imdb_id):
    """Fetch the chosen movie's full details and ask for confirmation."""
    data = await asyncio.to_thread(fetch_movie_by_id, imdb_id)
    if isinstance(data, str):
        await send(context, chat_id, OMDB_ERRORS.get(data, "خطا در دریافت اطلاعات."), menus.back_markup())
        return
    if data is None:
        await send(context, chat_id, "اطلاعات این فیلم پیدا نشد.", menus.back_markup())
        return

    movies = load_movies()
    title = data.get("Title", "")
    note = ""

    # Titles are unique in the collection. If this one is taken, add the year ("Alien (2023)")
    # so both can be kept, the same rule the apps use.
    if movie_adapter.find_by_title(movies, title) is not None:
        year = str(data.get("Year", ""))[:4]
        renamed = f"{title} ({year})" if year.isdigit() else ""
        if not renamed or movie_adapter.find_by_title(movies, renamed) is not None:
            await send(context, chat_id, f"«{title}» قبلاً در مجموعه است.", menus.back_markup())
            return
        note = f"\n\nℹ️ «{title}» از قبل در مجموعه بود، پس سال به نام اضافه شد."
        title = renamed

    poster_value = await asyncio.to_thread(poster.cache_poster, MOVIES_DIR, title, data.get("Poster", ""))
    movie = movie_from_omdb(data, poster_value)
    movie["Title"] = title
    context.user_data["pending"] = {"kind": "add", "movie": movie}
    text = menus.movie_card_text(movie) + note + "\n\n<b>این فیلم ذخیره شود؟</b>"
    await send(context, chat_id, text, menus.confirm_markup(), photo_path=poster_file(movie))


async def ask_confirm(context, chat_id, description, pending):
    context.user_data["pending"] = pending
    await send(context, chat_id, f"{description}\n\n<b>ذخیره شود؟</b>", menus.confirm_markup())


# ---------------------------------------------------------------- routing

async def route_button(query, context, data):
    chat_id = query.message.chat_id if query.message else query.from_user.id

    if data == menus.CB_MAIN:
        context.user_data.pop("await", None)
        return await show_main(query, context)
    if data == menus.CB_COLLECTION:
        return await show_collection(query, context)
    if data.startswith("pg:"):
        return await show_collection(query, context, page=int(data.split(":", 1)[1]))
    if data == menus.CB_FAVORITES:
        return await show_favorites(query, context)
    if data == menus.CB_STATS:
        return await show_stats(query, context)
    if data == menus.CB_RECOMMEND:
        return await show_recommendations(query, context)
    if data == menus.CB_SEARCH:
        context.user_data["await"] = ("search", "")
        return await show(query, context,
                          "نام فیلم، ژانر یا کارگردان را بفرستید:",
                          menus.back_markup())
    if data == menus.CB_ADD:
        context.user_data["await"] = ("add", "")
        return await show(query, context,
                          "نام فیلم یا سریال را برای افزودن بفرستید:",
                          menus.back_markup())
    if data == menus.CB_SETTINGS:
        return await show(query, context, menus.placeholder_text("⚙️ تنظیمات"), menus.back_markup())

    if data.startswith("mv:"):
        return await show_detail(query, context, data.split(":", 1)[1])

    if data.startswith(menus.CB_PICK):
        return await preview_add(context, chat_id, data[len(menus.CB_PICK):])

    if data.startswith(menus.CB_MORE):
        return await more_matches(context, chat_id, int(data[len(menus.CB_MORE):]))

    if data.startswith("fav:"):
        key = data.split(":", 1)[1]
        movie = movie_adapter.find_by_key(load_movies(), key)
        if movie is None:
            return await show_detail(query, context, key)
        new_value = not (movie.get("Favorite") is True)
        action = "به علاقه‌مندی‌ها اضافه شود" if new_value else "از علاقه‌مندی‌ها حذف شود"
        return await ask_confirm(
            context, chat_id,
            f"«{movie.get('Title', '')}» {action}.",
            {"kind": "update", "key": key, "changes": {"Favorite": new_value}},
        )

    if data.startswith("st:"):
        _, key, status = data.split(":", 2)
        movie = movie_adapter.find_by_key(load_movies(), key)
        if movie is None:
            return await show_detail(query, context, key)
        label = menus.STATUS_LABELS.get(status, status)
        return await ask_confirm(
            context, chat_id,
            f"وضعیت «{movie.get('Title', '')}» به «{label}» تغییر کند.",
            {"kind": "update", "key": key, "changes": {"status": status}},
        )

    if data.startswith("rt:"):
        key = data.split(":", 1)[1]
        context.user_data["await"] = ("rating", key)
        return await show(query, context,
                          "امتیاز شخصی را بین 0 تا 10 بفرستید (مثلاً 8.5):",
                          menus.back_markup())

    if data == menus.CB_CONFIRM_OK:
        return await confirm_pending(query, context, chat_id)
    if data == menus.CB_CONFIRM_NO:
        context.user_data.pop("pending", None)
        return await show(query, context, menus.CANCELLED_TEXT, menus.back_markup())

    logger.warning("Unknown callback data received: %r", data)
    return await show(query, context, menus.UNKNOWN_TEXT, menus.main_menu_markup())


async def confirm_pending(query, context, chat_id):
    pending = context.user_data.pop("pending", None)
    if not pending:
        return await show(query, context, menus.NOTHING_PENDING_TEXT, menus.main_menu_markup())

    if pending["kind"] == "add":
        movie = pending["movie"]
        store.mutate_collection(MOVIES_DIR, store.add_movie(movie))
        text = menus.movie_card_text(movie, heading=f"✅ «{movie['Title']}» ذخیره شد.")
        return await show(query, context, text, menus.back_markup(),
                          photo_path=poster_file(movie))

    key = pending["key"]
    store.mutate_collection(MOVIES_DIR, store.update_movie(key, pending["changes"]))
    return await show_detail(query, context, key)


async def route_text(update, context, text):
    chat_id = update.effective_chat.id
    stripped = text.strip()

    if stripped in MENU_KEYWORDS:
        context.user_data.pop("await", None)
        context.user_data.pop("pending", None)
        return await send(context, chat_id, menus.MAIN_MENU_TEXT, menus.main_menu_markup())

    waiting = context.user_data.pop("await", None)
    if waiting:
        kind, key = waiting
        if kind == "search":
            return await do_search(context, chat_id, stripped)
        if kind == "add":
            return await start_add(context, chat_id, stripped)
        if kind == "rating":
            value = _parse_rating(stripped)
            if value is None:
                context.user_data["await"] = ("rating", key)
                return await send(context, chat_id,
                                  "عدد معتبر نیست. عددی بین 0 تا 10 بفرستید.",
                                  menus.back_markup())
            movie = movie_adapter.find_by_key(load_movies(), key)
            if movie is None:
                return await send(context, chat_id, "این فیلم دیگر در مجموعه نیست.", menus.back_markup())
            return await ask_confirm(
                context, chat_id,
                f"امتیاز شخصی «{movie.get('Title', '')}» به {value:.1f} تغییر کند.",
                {"kind": "update", "key": key,
                 "changes": {"Personal Rating": f"{value:.1f}"}},
            )

    lowered = stripped.casefold()
    if stripped.startswith("جستجو"):
        query_text = stripped[len("جستجو"):].strip()
        if query_text:
            return await do_search(context, chat_id, query_text)
        context.user_data["await"] = ("search", "")
        return await send(context, chat_id, "نام فیلم، ژانر یا کارگردان را بفرستید:", menus.back_markup())
    if stripped.startswith("افزودن"):
        name = stripped[len("افزودن"):].strip()
        if name:
            return await start_add(context, chat_id, name)
        context.user_data["await"] = ("add", "")
        return await send(context, chat_id, "نام فیلم یا سریال را برای افزودن بفرستید:", menus.back_markup())
    if stripped == "آمار":
        return await route_button(_FakeQuery(context, chat_id), context, menus.CB_STATS)
    if stripped == "پیشنهاد":
        return await route_button(_FakeQuery(context, chat_id), context, menus.CB_RECOMMEND)
    if stripped == "مجموعه":
        return await route_button(_FakeQuery(context, chat_id), context, menus.CB_COLLECTION)
    if stripped == "علاقه‌مندی‌ها" or lowered == "favorites":
        return await route_button(_FakeQuery(context, chat_id), context, menus.CB_FAVORITES)

    await send(context, chat_id,
               "متوجه نشدم. از منو استفاده کنید یا بنویسید: «جستجو …» یا «افزودن …».",
               menus.main_menu_markup())


def _parse_rating(text):
    try:
        value = float(text.replace(",", ".").strip())
    except ValueError:
        return None
    return value if 0 <= value <= 10 else None


class _FakeQuery:
    """Lets typed commands reuse the button screens. Replies as new messages."""

    def __init__(self, context, chat_id):
        self.message = None
        self.from_user = type("User", (), {"id": chat_id})()
        self._context = context

    async def edit_message_text(self, *args, **kwargs):
        raise RuntimeError("typed commands never edit messages")

    async def answer(self):
        return None


# ---------------------------------------------------------------- handlers

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_message is None:
        return
    await update.effective_message.reply_text(
        menus.WELCOME_TEXT, reply_markup=menus.main_menu_markup()
    )


async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if query is None:
        return
    await query.answer()
    try:
        await route_button(query, context, query.data or "")
    except movie_adapter.CollectionError as error:
        logger.error("Collection error: %s", error)
        await _fail(query, context, "فایل movies.json پیدا نشد یا خوانده نشد.")
    except store.WriteBlocked:
        await _fail(query, context,
                    "برنامه دسکتاپ Movie Tracker در حال اجراست. آن را ببندید و دوباره تلاش کنید.")
    except store.DuplicateTitle:
        await _fail(query, context, "این عنوان قبلاً در مجموعه ثبت شده است.")


async def _fail(query, context, text):
    chat_id = query.message.chat_id if query.message else query.from_user.id
    await send(context, chat_id, text, menus.main_menu_markup())


async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    if message is None or not message.text:
        return
    try:
        await route_text(update, context, message.text)
    except movie_adapter.CollectionError as error:
        logger.error("Collection error: %s", error)
        await send(context, message.chat_id,
                   "فایل movies.json پیدا نشد یا خوانده نشد.", menus.main_menu_markup())
    except store.WriteBlocked:
        await send(context, message.chat_id,
                   "برنامه دسکتاپ Movie Tracker در حال اجراست. آن را ببندید و دوباره تلاش کنید.",
                   menus.main_menu_markup())
    except store.DuplicateTitle:
        await send(context, message.chat_id,
                   "این عنوان قبلاً در مجموعه ثبت شده است.", menus.main_menu_markup())


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE):
    logger.error("Unhandled error", exc_info=context.error)


def build_application(token):
    application = Application.builder().token(token).build()
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CallbackQueryHandler(button_callback))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))
    application.add_error_handler(on_error)
    return application


def get_token():
    token = os.environ.get(TOKEN_ENV_VAR, "").strip()
    if not token:
        print(
            f"Missing {TOKEN_ENV_VAR}. Set it in your terminal, then run again. "
            "See the comments at the top of bot.py.",
            file=sys.stderr,
        )
        sys.exit(1)
    return token


def main():
    if FOLDER_PROBLEM:
        print(FOLDER_PROBLEM, file=sys.stderr)
        sys.exit(1)
    logger.info("Movie folder: %s", MOVIES_DIR)
    application = build_application(get_token())
    logger.info("Bot is starting. Press Ctrl+C to stop.")
    try:
        application.run_polling(allowed_updates=Update.ALL_TYPES)
    except TelegramError as error:
        logger.error("Telegram error: %s", error)
        sys.exit(1)


if __name__ == "__main__":
    main()
