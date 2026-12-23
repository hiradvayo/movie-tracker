import base64
import io
import json
import os
import shutil
import tempfile
import unittest

from PIL import Image

import export_for_phone as export


def make_folder(movies, pictures):
    folder = tempfile.mkdtemp()
    os.makedirs(os.path.join(folder, "posters"))
    with open(os.path.join(folder, "movies.json"), "w", encoding="utf-8") as file:
        json.dump(movies, file)
    for name in pictures:
        Image.new("RGB", (800, 1200), (200, 30, 30)).save(os.path.join(folder, "posters", name), "JPEG")
    return folder


class ExportForPhoneTests(unittest.TestCase):
    def setUp(self):
        self.folder = make_folder(
            [
                {"Title": "Heat", "Poster": "posters\\Heat.jpg"},       # Windows-style path
                {"Title": "Alien", "Poster": "posters/Alien.jpg"},
                {"Title": "Gone", "Poster": "posters\\Gone.jpg"},       # file missing
                {"Title": "Web", "Poster": "https://example.com/a.jpg"},
                {"Title": "None", "Poster": ""},
            ],
            ["Heat.jpg", "Alien.jpg"],
        )
        self.addCleanup(shutil.rmtree, self.folder, True)

    def test_posters_are_embedded_and_counted(self):
        movies, found, missing = export.build_export(self.folder)
        self.assertEqual((found, missing), (2, 3))
        by_title = {m["Title"]: m for m in movies}
        self.assertTrue(by_title["Heat"]["PosterData"].startswith("data:image/jpeg;base64,"))
        self.assertIn("PosterData", by_title["Alien"])
        for title in ("Gone", "Web", "None"):
            self.assertNotIn("PosterData", by_title[title])

    def test_pictures_are_shrunk(self):
        movies, _, _ = export.build_export(self.folder)
        data = movies[0]["PosterData"].split(",", 1)[1]
        image = Image.open(io.BytesIO(base64.b64decode(data)))
        self.assertLessEqual(max(image.size), export.MAX_SIDE)

    def test_original_file_is_left_alone(self):
        path = os.path.join(self.folder, "movies.json")
        before = open(path, encoding="utf-8").read()
        export.build_export(self.folder)
        self.assertEqual(open(path, encoding="utf-8").read(), before)

    def test_command_writes_the_file(self):
        self.assertEqual(export.main(["--folder", self.folder]), 0)
        written = json.load(open(os.path.join(self.folder, export.OUTPUT_NAME), encoding="utf-8"))
        self.assertEqual(len(written), 5)

    def test_missing_movies_json_is_a_clear_error(self):
        empty = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, empty, True)
        self.assertEqual(export.main(["--folder", empty]), 1)

    def test_broken_picture_does_not_crash(self):
        with open(os.path.join(self.folder, "posters", "Heat.jpg"), "wb") as file:
            file.write(b"not a picture")
        movies, found, _ = export.build_export(self.folder)
        self.assertEqual(found, 1)


if __name__ == "__main__":
    unittest.main()
