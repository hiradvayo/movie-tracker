import asyncio
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bot  # noqa: E402
import menus  # noqa: E402

RESULTS = [
    {"Title": "Alien", "Year": "1979", "imdbID": "tt0078748", "Type": "movie", "Poster": "https://img.test/alien.jpg"},
    {"Title": "Aliens", "Year": "1986", "imdbID": "tt0090605", "Type": "movie", "Poster": "https://img.test/aliens.jpg"},
    {"Title": "Alien: Isolation", "Year": "2014", "imdbID": "tt2", "Type": "game", "Poster": "N/A"},
]


def details(title="Alien", year="1979", imdb="tt0078748"):
    return {"Response": "True", "Title": title, "Year": year, "Type": "movie", "Genre": "Horror, Sci-Fi",
            "Director": "Ridley Scott", "Runtime": "117 min", "imdbRating": "8.5", "Ratings": [],
            "Poster": "https://img.test/p.jpg", "imdbID": imdb}


class FakeTelegram:
    """Records what the bot would have sent."""

    def __init__(self, fail_album=False):
        self.messages, self.albums, self.photos = [], [], []
        self.fail_album = fail_album

    async def send_message(self, chat_id, text, parse_mode=None, reply_markup=None):
        self.messages.append({"text": text, "markup": reply_markup})

    async def send_media_group(self, chat_id, media):
        if self.fail_album:
            raise bot.TelegramError("bad image")
        self.albums.append(media)

    async def send_photo(self, chat_id, photo, caption=None, parse_mode=None, reply_markup=None):
        self.photos.append(caption)


class FakeContext:
    def __init__(self, **kwargs):
        self.bot = FakeTelegram(**kwargs)
        self.user_data = {}


def run(coroutine):
    return asyncio.run(coroutine)


def callbacks(markup):
    return [button.callback_data for row in markup.inline_keyboard for button in row]


class MenuTests(unittest.TestCase):
    def test_list_is_numbered_and_escaped(self):
        text = menus.matches_text("a<b", RESULTS, 23)
        self.assertIn("23 نتیجه", text)
        self.assertIn("a&lt;b", text)
        self.assertIn("1. <b>Alien</b>  1979 • فیلم", text)
        self.assertIn("3. <b>Alien: Isolation</b>  2014 • بازی", text)

    def test_buttons_pick_by_imdb_id_and_stay_inside_the_64_byte_limit(self):
        markup = menus.matches_markup(RESULTS, total=23, shown=3, next_page=2)
        data = callbacks(markup)
        self.assertEqual(data[:3], ["pick:tt0078748", "pick:tt0090605", "pick:tt2"])
        self.assertIn("more:2", data)
        self.assertEqual(data[-1], menus.CB_MAIN)
        self.assertTrue(all(len(item.encode()) <= 64 for item in data))

    def test_no_more_button_when_everything_is_shown(self):
        data = callbacks(menus.matches_markup(RESULTS, total=3, shown=3, next_page=2))
        self.assertFalse(any(item.startswith("more:") for item in data))

    def test_numbers_continue_on_the_next_page(self):
        markup = menus.matches_markup(RESULTS, total=23, shown=13, first_number=11, next_page=3)
        self.assertTrue(markup.inline_keyboard[0][0].text.startswith("11."))


class AddFlowTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.write_library([])
        for patcher in (
            mock.patch.object(bot, "MOVIES_DIR", self.folder),
            mock.patch.object(bot.poster, "cache_poster", lambda folder, title, url, **k: ""),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def write_library(self, movies):
        with open(os.path.join(self.folder, "movies.json"), "w", encoding="utf-8") as file:
            json.dump(movies, file)

    def test_several_matches_send_an_album_and_a_numbered_choice_list(self):
        context = FakeContext()
        with mock.patch.object(bot, "search_movies", return_value={"results": RESULTS, "total": 23}):
            run(bot.start_add(context, 1, "alien"))

        self.assertEqual(len(context.bot.albums), 1)
        self.assertEqual(len(context.bot.albums[0]), 2)                       # only matches that have a poster
        self.assertIn("1. Alien (1979)", context.bot.albums[0][0].caption)
        message = context.bot.messages[-1]
        self.assertIn("کدام یک", message["text"])
        self.assertIn("more:2", callbacks(message["markup"]))
        self.assertEqual(context.user_data["matches"]["total"], 23)
        self.assertNotIn("pending", context.user_data)                         # nothing chosen, nothing saved

    def test_the_list_still_works_when_the_album_cannot_be_sent(self):
        context = FakeContext(fail_album=True)
        with mock.patch.object(bot, "search_movies", return_value={"results": RESULTS, "total": 3}):
            run(bot.start_add(context, 1, "alien"))
        self.assertEqual(context.bot.albums, [])
        self.assertIn("pick:tt0078748", callbacks(context.bot.messages[-1]["markup"]))

    def test_one_match_goes_straight_to_the_confirmation(self):
        context = FakeContext()
        with mock.patch.object(bot, "search_movies", return_value={"results": RESULTS[:1], "total": 1}), \
             mock.patch.object(bot, "fetch_movie_by_id", return_value=details()):
            run(bot.start_add(context, 1, "alien 1979"))
        self.assertEqual(context.user_data["pending"]["movie"]["Title"], "Alien")
        self.assertIn("ذخیره شود", context.bot.messages[-1]["text"])

    def test_choosing_a_match_asks_for_confirmation_with_that_movie(self):
        context = FakeContext()
        with mock.patch.object(bot, "fetch_movie_by_id", return_value=details("Aliens", "1986", "tt0090605")) as fetch:
            run(bot.route_button(bot._FakeQuery(context, 1), context, "pick:tt0090605"))
        fetch.assert_called_once_with("tt0090605")
        self.assertEqual(context.user_data["pending"]["movie"]["Title"], "Aliens")

    def test_a_title_already_in_the_collection_gets_the_year(self):
        self.write_library([{"Title": "Alien", "Movie_type": "movie", "Year": "1979"}])
        context = FakeContext()
        with mock.patch.object(bot, "fetch_movie_by_id", return_value=details("Alien", "2099", "tt9")):
            run(bot.preview_add(context, 1, "tt9"))
        self.assertEqual(context.user_data["pending"]["movie"]["Title"], "Alien (2099)")
        self.assertIn("سال به نام اضافه شد", context.bot.messages[-1]["text"])

    def test_the_exact_same_movie_twice_is_refused(self):
        self.write_library([{"Title": "Alien", "Movie_type": "movie", "Year": "1979"},
                            {"Title": "Alien (1979)", "Movie_type": "movie", "Year": "1979"}])
        context = FakeContext()
        with mock.patch.object(bot, "fetch_movie_by_id", return_value=details("Alien", "1979")):
            run(bot.preview_add(context, 1, "tt0078748"))
        self.assertNotIn("pending", context.user_data)
        self.assertIn("قبلاً در مجموعه", context.bot.messages[-1]["text"])

    def test_more_results_continue_the_numbering(self):
        context = FakeContext()
        context.user_data["matches"] = {"query": "alien", "page": 1, "total": 13, "shown": 10}
        page2 = {"results": RESULTS, "total": 13}
        with mock.patch.object(bot, "search_movies", return_value=page2) as search:
            run(bot.route_button(bot._FakeQuery(context, 1), context, "more:2"))
        search.assert_called_once_with("alien", 2)
        self.assertIn("11. <b>Alien</b>", context.bot.messages[-1]["text"])
        self.assertEqual(context.user_data["matches"]["shown"], 13)

    def test_an_expired_search_says_so(self):
        context = FakeContext()
        run(bot.more_matches(context, 1, 2))
        self.assertIn("منقضی", context.bot.messages[-1]["text"])

    def test_errors_have_persian_messages(self):
        for answer, expected in (("TOO_MANY", "خیلی زیاد"), ("NO_INTERNET", "اینترنت"), (None, "پیدا نشد")):
            context = FakeContext()
            with mock.patch.object(bot, "search_movies", return_value=answer):
                run(bot.start_add(context, 1, "x"))
            self.assertIn(expected, context.bot.messages[-1]["text"])
            self.assertNotIn("pending", context.user_data)


if __name__ == "__main__":
    unittest.main()
