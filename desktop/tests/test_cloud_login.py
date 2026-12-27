import json
import os
import shutil
import tempfile
import time
import tkinter as tk
import unittest
from unittest import mock

import cloud_sync
from support_supabase import MockSupabase

ROOT = None          # one Tk root for the whole file (a second root can crash Tk on macOS)
HAVE_DISPLAY = True


def setUpModule():
    global ROOT, HAVE_DISPLAY
    try:
        ROOT = tk.Tk()
        ROOT.withdraw()
    except tk.TclError:               # no screen available (for example a bare server)
        HAVE_DISPLAY = False


def tearDownModule():
    if ROOT is not None:
        ROOT.destroy()


def walk(widget):
    for child in widget.winfo_children():
        yield child
        yield from walk(child)


def pump(root, seconds=0.1):
    end = time.time() + seconds
    while time.time() < end:
        root.update()
        time.sleep(0.01)


class CloudLoginTests(unittest.TestCase):
    def setUp(self):
        if not HAVE_DISPLAY:
            self.skipTest("needs a display")
        self.server = MockSupabase()
        self.addCleanup(self.server.stop)

        self.data = tempfile.mkdtemp()
        self.app = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.data, True)
        self.addCleanup(shutil.rmtree, self.app, True)

        patcher = mock.patch.dict(os.environ, {
            "MOVIE_TRACKER_DATA": self.data,
            "MOVIE_TRACKER_SUPABASE_URL": self.server.url,
            "MOVIE_TRACKER_SUPABASE_KEY": "sb_publishable_test",
        })
        patcher.start()
        self.addCleanup(patcher.stop)

        import login
        self.login = login
        self.root = self.window()

    def window(self):
        top = tk.Toplevel(ROOT)
        self.addCleanup(lambda: top.winfo_exists() and top.destroy())
        return top

    def screen(self, root=None):
        return self.login.LoginScreen(root or self.root, self.app, on_success=lambda: None)

    def buttons(self, screen):
        return {w.cget("text"): w for w in walk(screen.content) if w.winfo_class() == "Label" and w.cget("text")}

    def test_the_account_button_only_appears_when_accounts_are_set_up(self):
        screen = self.screen()
        pump(ROOT)
        self.assertIn("☁  Sign in with an account", self.buttons(screen))
        screen.close()

        with mock.patch.dict(os.environ, {"MOVIE_TRACKER_SUPABASE_URL": "", "MOVIE_TRACKER_SUPABASE_KEY": ""}):
            plain = self.screen(self.window())
            pump(ROOT)
            self.assertNotIn("☁  Sign in with an account", {w.cget("text") for w in walk(plain.content) if w.winfo_class() == "Label"})

    def test_create_account_then_sign_in_on_another_computer_gets_the_same_movies(self):
        screen = self.screen()
        screen.show_cloud(creating=True)
        screen.email_entry.insert(0, "Sara@Example.com")
        screen.password_entry.insert(0, "secret1")
        screen.confirm_entry.insert(0, "secret1")
        screen.submit_cloud()

        self.assertIsNotNone(screen.profile)
        self.assertTrue(screen.profile["cloud"])
        self.assertEqual(screen.profile["name"], "sara@example.com")
        folder = screen.profile["folder"]
        self.assertTrue(os.path.isdir(folder))
        self.assertTrue(os.path.basename(folder).startswith("cloud-"))

        # add movies the way the app does, then close
        sync = screen.profile["sync"]
        sync.after_save([{"Title": "Heat", "Year": "1995"}, {"Title": "Alien", "Year": "1979"}])
        sync.finish()
        self.assertEqual(self.server.titles("sara@example.com"), ["alien", "heat"])
        screen.close()

        # "another computer": a brand-new data folder and app folder
        other_data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, other_data, True)
        with mock.patch.dict(os.environ, {"MOVIE_TRACKER_DATA": other_data}):
            second = self.screen(self.window())
            second.show_cloud(creating=False)
            second.email_entry.insert(0, "sara@example.com")
            second.password_entry.insert(0, "secret1")
            second.submit_cloud()

            self.assertIsNotNone(second.profile)
            saved = json.load(open(os.path.join(second.profile["folder"], "movies.json"), encoding="utf-8"))
            self.assertEqual(sorted(m["Title"] for m in saved), ["Alien", "Heat"])

    def test_wrong_password_shows_a_message_and_does_not_log_in(self):
        cloud_sync.Cloud(self.server.url, "k").sign_up("sara@example.com", "secret1")
        screen = self.screen()
        screen.show_cloud(creating=False)
        screen.email_entry.insert(0, "sara@example.com")
        screen.password_entry.insert(0, "nope-nope")
        screen.submit_cloud()
        self.assertIsNone(screen.profile)
        self.assertEqual(screen.error_label.cget("text"), "Wrong email or password.")

    def test_sign_up_that_needs_email_confirmation_says_so(self):
        self.server.confirm_email = True
        screen = self.screen()
        screen.show_cloud(creating=True)
        screen.email_entry.insert(0, "kim@example.com")
        screen.password_entry.insert(0, "secret1")
        screen.confirm_entry.insert(0, "secret1")
        screen.submit_cloud()
        self.assertIsNone(screen.profile)
        self.assertIn("confirmation link", screen.error_label.cget("text"))

    def test_mismatched_passwords_are_caught_before_asking_the_server(self):
        screen = self.screen()
        screen.show_cloud(creating=True)
        screen.email_entry.insert(0, "sara@example.com")
        screen.password_entry.insert(0, "secret1")
        screen.confirm_entry.insert(0, "different")
        screen.submit_cloud()
        self.assertEqual(self.server.users, [])
        self.assertIn("do not match", screen.error_label.cget("text"))


if __name__ == "__main__":
    unittest.main()
