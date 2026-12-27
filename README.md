**English** · [فارسی](README.fa.md)

# 🎬 Movie Tracker

[![Tests](../../actions/workflows/tests.yml/badge.svg)](../../actions/workflows/tests.yml)
[![Web app](../../actions/workflows/pages.yml/badge.svg)](../../actions/workflows/pages.yml)
![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)

Keep track of the movies and series you watch: ratings, status, posters and where to stream them.
One collection, on **your computer**, **your Android phone** and **your iPhone**.

| | What it is | Where |
|---|---|---|
| 🖥 **Desktop app** | Python + Tkinter, dark theme, profiles with passwords | [`desktop/`](desktop) |
| 📱 **Phone app** | Installable web app (works offline). On iPhone: add to Home Screen. On Android: also an APK | [`web/`](web), [`android/`](android) |
| ☁️ **Cloud accounts** *(optional)* | Sign in with an email and password and your movies follow you to every device | [`supabase/`](supabase), [`docs/CLOUD-ACCOUNTS.md`](docs/CLOUD-ACCOUNTS.md) |
| 🤖 **Telegram bot** *(optional)* | Look at or add to your collection from Telegram | [`desktop/bot.py`](desktop/bot.py) |

## Features

- Poster grid with search, filters (All / Movies / Series / Watching / Dropped) and sorting
- Half-star personal ratings, IMDb and Rotten Tomatoes scores, favourites, statistics
- **Fill from OMDb**: type a title, pick the right match from a list with posters (many movies share a name), and the details and poster are filled in
- "Watch on" buttons that open Namava and Filimo searches for the title
- Several profiles, each with its own password and its own movies
- **The phone app speaks English and Persian (فارسی)**, with right-to-left layout, and has a built-in help guide in both languages (Profile → Help; it can also be opened before signing in)
- Backup to and import from a plain `movies.json` file, or a **backup with posters** that also keeps the pictures. `desktop/export_for_phone.py` moves a PC collection, posters included, to the phone
- Works offline; with cloud accounts, changes made offline are sent when you are back online

## Downloads

Every change to the apps is built automatically into the [**Latest build**](../../releases/tag/latest) release (PC zip, Android APK, web zip). Numbered releases are the stable ones. Grab the PC app and the Android APK from the [**Releases**](../../releases) page. On iPhone there is nothing to download:
open the web app in Safari and add it to your Home Screen.

## Try it

**On a phone** (Android or iPhone): open the web app's address, then add it to your Home Screen.
Setup, including how to publish your own copy for free with GitHub Pages: [`docs/IPHONE.md`](docs/IPHONE.md) · [`docs/ANDROID.md`](docs/ANDROID.md)  (فارسی: [آیفون](docs/IPHONE.fa.md) · [اندروید](docs/ANDROID.fa.md))

**On a computer:**

```bash
cd desktop
pip install -r requirements.txt pillow
export OMDB_API_KEY=your_free_key      # from https://www.omdbapi.com/apikey.aspx
python main.py
```

A sample collection is in [`desktop/movies.sample.json`](desktop/movies.sample.json).
Your own movies are saved in your user folder, never in this repository.

**PC app step by step (English and فارسی):** [`desktop/README.md`](desktop/README.md)

## Your data stays yours

This repository contains **code only**: no movies, no profiles, no passwords, no API keys, no tokens
and no signing keys. See [`docs/SAFETY.md`](docs/SAFETY.md) for exactly what is public, what is secret,
and how cloud accounts keep everyone's movies private.

## Project layout

```
web/        the phone app (plain JavaScript, no build step)  -> published with GitHub Pages
desktop/    the PC app, the Telegram bot and their unit tests  (Python)
android/    a thin Android wrapper that turns web/ into an APK
supabase/   schema.sql: the database table and privacy rules for cloud accounts
docs/       setup guides (English and Persian: *.md and *.fa.md)
.github/    automatic tests, website publishing and APK building
```

## Running the tests

```bash
cd desktop
python -m unittest discover -s tests
```

## Contributing

Issues and pull requests are welcome. Please run the tests first and never commit personal data or keys
(`.gitignore` already blocks the usual files).

## License

[MIT](LICENSE)
