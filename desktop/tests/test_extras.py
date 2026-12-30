import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import cloud_sync
import extras
import menus
import store


class ExtrasTests(unittest.TestCase):
    def test_tags_are_tidied(self):
        self.assertEqual(extras.normalize_tags(" cinema، Family,family ;  x "), "cinema, Family, x")
        self.assertEqual(extras.normalize_tags(None), "")

    def test_all_tags_ignore_case(self):
        movies = [{"Tags": "Weekend, Family"}, {"Tags": "weekend"}, {}]
        self.assertEqual(extras.all_tags(movies), [("Weekend", 2), ("Family", 1)])
        self.assertTrue(extras.has_tag(movies[1], "WEEKEND"))

    def test_dates(self):
        self.assertEqual(extras.clean_date(" ۲۰۲۶-۰۱-۰۵ "), "2026-01-05")
        self.assertTrue(extras.is_real_date("2026-02-28"))
        for bad in ("2026-02-30", "20260228", "yesterday"):
            self.assertFalse(extras.is_real_date(bad), bad)

    def test_date_only_stamped_when_newly_seen(self):
        new = {"status": "Saw"}
        extras.stamp_watched(new)
        self.assertEqual(new["Watched"], extras.today())

        already = {"status": "Saw", "Watched": ""}
        extras.stamp_watched(already, "Saw")
        self.assertEqual(already["Watched"], "")

        kept = {"status": "Saw", "Watched": "2020-01-01"}
        extras.stamp_watched(kept, "Later")
        self.assertEqual(kept["Watched"], "2020-01-01")

    def test_bot_status_change_stamps_the_date(self):
        movies = [{"Title": "Heat", "status": "Later"}]
        key = store.movie_adapter.title_key("Heat") if hasattr(store.movie_adapter, "title_key") else None
        key = key or menus.movie_key_for(movies[0])
        store.update_movie(key, {"status": "Saw"})(movies)
        self.assertEqual(movies[0]["Watched"], extras.today())

    def test_card_shows_the_new_fields(self):
        card = menus.movie_card_text({"Title": "Heat", "Tags": "A & B", "Watched": "2026-01-05"})
        self.assertIn("A &amp; B", card)
        self.assertIn("2026-01-05", card)

    def test_sync_keeps_the_new_fields(self):
        movie = cloud_sync.normalize({"Title": "Heat", "Tags": "Weekend", "Watched": "2026-01-05"})
        self.assertEqual((movie["Tags"], movie["Watched"]), ("Weekend", "2026-01-05"))


class ReviewTests(unittest.TestCase):
    def test_one_year(self):
        movies = [
            {"Title": "A", "status": "Saw", "Watched": "2026-03-04", "Runtime": "118 min", "Genre": "Drama, War",
             "Personal Rating": "8.0", "Favorite": True},
            {"Title": "B", "status": "Saw", "Watched": "2026-03-30", "Movie_type": "series", "Runtime": "50 min",
             "Genre": "Drama", "Personal Rating": "0.0"},
            {"Title": "C", "status": "Saw", "Watched": "2025-01-01"},
            {"Title": "D", "status": "Later", "Watched": "2026-05-05"},
        ]
        self.assertEqual(extras.review_years(movies), ["2026", "2025"])
        data = extras.review(movies, "2026")
        self.assertEqual((data["total"], data["films"], data["series"], data["hours"]), (2, 1, 1, 2))
        self.assertEqual((data["average"], data["favorites"], data["months"][2]), (8.0, 1, 2))
        self.assertEqual(data["genres"], [("Drama", 2), ("War", 1)])
        self.assertEqual([m["Title"] for m in data["top"]], ["A"])


class UpgradeTests(unittest.TestCase):
    def test_old_saved_copy_is_not_uploaded_again(self):
        import tempfile
        movie = {"Title": "Heat", "status": "Saw"}
        old = cloud_sync.normalize(movie)
        del old["Watched"], old["Tags"]                  # as saved by the previous version

        with tempfile.TemporaryDirectory() as folder:
            sync = cloud_sync.Sync(None, folder)
            sync.state["snapshot"] = {cloud_sync.title_key("Heat"): old}
            sync.record([movie])
            self.assertEqual(sync.pending(), 0)


if __name__ == "__main__":
    unittest.main()
