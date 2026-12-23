import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import menus  # noqa: E402


def all_buttons(markup):
    return [b for row in markup.inline_keyboard for b in row]


class MenuTests(unittest.TestCase):
    def test_callback_data_fits_telegram_limit(self):
        for data, _label in menus.MENU_ITEMS:
            self.assertLessEqual(len(data.encode("utf-8")), 64)

    def test_main_menu_has_every_item(self):
        buttons = all_buttons(menus.main_menu_markup())
        self.assertEqual(
            sorted(b.callback_data for b in buttons),
            sorted(data for data, _label in menus.MENU_ITEMS),
        )

    def test_back_markup_points_to_main_menu_by_default(self):
        button = all_buttons(menus.back_markup())[0]
        self.assertEqual(button.callback_data, menus.CB_MAIN)

    def test_detail_markup_has_favorite_status_and_rating_buttons(self):
        movie = {"Title": "Inception", "Favorite": False, "status": "Saw"}
        data = [b.callback_data for b in all_buttons(menus.detail_markup(movie))]
        self.assertTrue(any(d.startswith("fav:") for d in data))
        self.assertEqual(sum(1 for d in data if d.startswith("st:")), 3)
        self.assertTrue(any(d.startswith("rt:") for d in data))
        for item in data:
            self.assertLessEqual(len(item.encode("utf-8")), 64)

    def test_movie_list_pages_and_nav(self):
        movies = [{"Title": f"Movie {i}"} for i in range(20)]
        markup = menus.movie_list_markup(movies, page=1, paged=True)
        data = [b.callback_data for b in all_buttons(markup)]
        self.assertIn("pg:0", data)
        self.assertIn("pg:2", data)
        self.assertEqual(sum(1 for d in data if d.startswith("mv:")), menus.PAGE_SIZE)

    def test_card_escapes_html(self):
        movie = {"Title": "<b>x</b>", "Movie_type": "movie", "status": "Saw"}
        text = menus.movie_card_text(movie)
        self.assertNotIn("<b>x</b>", text)
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", text)


if __name__ == "__main__":
    unittest.main()
