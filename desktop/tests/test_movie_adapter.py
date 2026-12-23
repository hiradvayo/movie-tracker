import json
import os
import shutil
import tempfile
import unittest

import movie_adapter as adapter

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, "fixtures", "tracker")


def raw_movies():
    with open(os.path.join(FIXTURE, "movies.json"), encoding="utf-8") as f:
        return json.load(f)


class LoadCollectionTests(unittest.TestCase):
    def test_loads_all_entries_from_fixture(self):
        movies = adapter.load_collection(FIXTURE)
        self.assertEqual(len(movies), len(raw_movies()))

    def test_fixture_matches_schema(self):
        movies = adapter.load_collection(FIXTURE)
        self.assertEqual(adapter.validate(movies), [])

    def test_missing_folder_raises(self):
        with self.assertRaises(adapter.CollectionError):
            adapter.load_collection(os.path.join(HERE, "no_such_folder"))

    def test_missing_movies_file_raises_instead_of_empty_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copy(os.path.join(FIXTURE, "storage.py"), tmp)
            with self.assertRaises(adapter.CollectionError):
                adapter.load_collection(tmp)

    def test_working_directory_is_restored(self):
        before = os.getcwd()
        adapter.load_collection(FIXTURE)
        self.assertEqual(os.getcwd(), before)


class QueryTests(unittest.TestCase):
    def setUp(self):
        self.movies = adapter.load_collection(FIXTURE)

    def test_find_by_title_ignores_case(self):
        movie = adapter.find_by_title(self.movies, "  pulp FICTION ")
        self.assertIsNotNone(movie)
        self.assertEqual(movie["Title"], "Pulp Fiction")

    def test_find_by_title_missing_returns_none(self):
        self.assertIsNone(adapter.find_by_title(self.movies, "Not A Real Title"))

    def test_search_matches_title_genre_or_director(self):
        titles = [m["Title"] for m in adapter.search(self.movies, "tarantino")]
        self.assertIn("Pulp Fiction", titles)
        self.assertTrue(adapter.search(self.movies, "drama"))

    def test_empty_search_returns_nothing(self):
        self.assertEqual(adapter.search(self.movies, "   "), [])

    def test_favorites_matches_raw_flags(self):
        expected = sum(1 for m in raw_movies() if m["Favorite"] is True)
        self.assertEqual(len(adapter.favorites(self.movies)), expected)

    def test_by_status(self):
        saw = adapter.by_status(self.movies, "Saw")
        self.assertEqual(len(saw), sum(1 for m in raw_movies() if m["status"] == "Saw"))

    def test_summary_counts_add_up(self):
        stats = adapter.summary(self.movies)
        self.assertEqual(stats["total"], stats["movies"] + stats["series"])
        self.assertEqual(stats["total"], len(self.movies))


class ValidateTests(unittest.TestCase):
    def test_reports_missing_key(self):
        problems = adapter.validate([{"Title": "X", "Movie_type": "movie"}])
        self.assertTrue(any("missing keys" in p for p in problems))

    def test_reports_season_on_movie(self):
        movie = {key: "" for key in adapter.REQUIRED_KEYS}
        movie.update({"Title": "X", "Movie_type": "movie", "season": "2"})
        problems = adapter.validate([movie])
        self.assertTrue(any("season/episode" in p for p in problems))


class PosterTests(unittest.TestCase):
    def test_windows_separator_resolves_to_existing_file(self):
        movie = {"Poster": "posters\\Narcos.jpg"}
        path = adapter.poster_path(FIXTURE, movie)
        self.assertIsNotNone(path)
        self.assertTrue(os.path.isfile(path))

    def test_missing_poster_returns_none(self):
        self.assertIsNone(adapter.poster_path(FIXTURE, {"Poster": "posters\\Nope.jpg"}))

    def test_empty_poster_returns_none(self):
        self.assertIsNone(adapter.poster_path(FIXTURE, {"Poster": ""}))


if __name__ == "__main__":
    unittest.main()
