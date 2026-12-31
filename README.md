<p align="center">
  <img src="docs/images/banner.png" alt="Movie Tracker: PC, Android and iPhone" width="100%">
</p>

<p align="center">
  <a href="https://hiradvayo.github.io/movie-tracker/"><b>▶ Open the web app</b></a> &nbsp;·&nbsp;
  <a href="../../releases/tag/latest"><b>⬇ Download</b></a> &nbsp;·&nbsp;
  <a href="#-documentation">Docs</a> &nbsp;·&nbsp;
  <a href="README.fa.md">فارسی</a>
</p>

<p align="center">
  <a href="../../actions/workflows/tests.yml"><img alt="Tests" src="../../actions/workflows/tests.yml/badge.svg"></a>
  <a href="../../actions/workflows/pages.yml"><img alt="Web app" src="../../actions/workflows/pages.yml/badge.svg"></a>
  <a href="../../releases"><img alt="Latest release" src="https://img.shields.io/github/v/release/hiradvayo/movie-tracker?include_prereleases&label=release"></a>
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue.svg">
  <img alt="Languages: English and Persian" src="https://img.shields.io/badge/languages-English%20%7C%20%D9%81%D8%A7%D8%B1%D8%B3%DB%8C-8b5cf6">
</p>

# 🎬 Movie Tracker

Keep track of every movie and series you have watched, want to watch, or dropped: with posters, half-star ratings and links to where you can stream them. One collection that follows you from your **computer** to your **Android phone** and your **iPhone**.

> **New here?** Open the [web app](https://hiradvayo.github.io/movie-tracker/), tap **Create an account**, and you are done. On iPhone: Share → *Add to Home Screen*.

<p align="center">
  <img src="docs/images/gallery-en.png" alt="The phone app: library, the match list, a movie page and Surprise me" width="100%">
</p>

## ✨ What it does

| | |
|---|---|
| 🖼 **Poster library** | A poster grid with search, filters (All / Movies / Series / Watching / Dropped) and sorting. |
| 🔍 **Fill from OMDb** | Type a title, and pick the right one from a list **with posters**, years and types: many movies share a name. Details and poster are filled in for you. |
| 🎲 **Surprise me** | Cannot decide? One tap picks a random movie from your *Later* list. |
| 🏷 **Your own lists** | Add tags such as *Weekend* or *Family* and open that list with one tap. |
| ✨ **Year in review** | What you watched this year: totals, hours, top rated, genres and each month. |
| 🌓 **Light or dark** | The phone app follows your phone, or choose one. |
| ⭐ **Your ratings** | Half-star personal ratings next to IMDb and Rotten Tomatoes, favorites, status, and statistics. |
| ▶ **Where to watch** | One tap opens a search for the title on Namava and Filimo. |
| ☁️ **Accounts that follow you** | Sign in on any device and see the same movies and posters. Changes made offline are sent later. *(optional, free)* |
| 🌐 **English and فارسی** | The phone and PC apps are fully translated, with Persian text reading right to left; the Telegram bot is Persian. A welcome tour and a help guide in both languages are built in. |
| 🤖 **Telegram bot** | Look at, search and add to your collection from Telegram, with the same poster match list. *(optional)* |
| 💾 **Your data stays yours** | Backups and imports as plain files, posters included. Nothing is sold or shared. |

## 📱 Screenshots

<table>
  <tr>
    <td align="center"><b>English</b></td>
    <td align="center"><b>فارسی</b></td>
  </tr>
  <tr>
    <td><img src="docs/images/phone-en-library.png" width="260" alt="Library"> <img src="docs/images/phone-en-matches.png" width="260" alt="Match list"></td>
    <td><img src="docs/images/phone-fa-library.png" width="260" alt="کتابخانه"> <img src="docs/images/phone-fa-matches.png" width="260" alt="فهرست نتایج"></td>
  </tr>
</table>

<details>
<summary><b>🖥 The PC app</b> (click to open)</summary>

<img src="docs/images/pc-en-main.png" alt="The PC app, English" width="100%">
<img src="docs/images/pc-fa-main.png" alt="The PC app, Persian" width="100%">

</details>

<details>
<summary><b>More phone screens</b></summary>

<img src="docs/images/phone-en-movie.png" width="220" alt="A movie"> <img src="docs/images/phone-en-stats.png" width="220" alt="Statistics"> <img src="docs/images/phone-en-profile.png" width="220" alt="Profile"> <img src="docs/images/phone-en-help.png" width="220" alt="Built-in help">

</details>

*All screenshots use made-up movies and generated poster art.*

## ⬇ Get it

| Where | How |
|---|---|
| 🍎 **iPhone / iPad** | Open **[hiradvayo.github.io/movie-tracker](https://hiradvayo.github.io/movie-tracker/)** in Safari → **Share** → **Add to Home Screen**. Free, no App Store. ([guide](docs/IPHONE.md)) |
| 🤖 **Android** | Open the same address in Chrome and **Install app**, or download the **APK** from [Releases](../../releases). ([guide](docs/ANDROID.md)) |
| 🖥 **Windows / macOS / Linux** | Download the PC zip from [Releases](../../releases), unzip, then `pip install -r requirements.txt pillow` and `python main.py`. ([step by step](desktop/README.md)) |
| 🌐 **Host it yourself** | Fork this repository, turn on GitHub Pages: the web app publishes itself. |

Every change to the apps is built automatically into the [**Latest build**](../../releases/tag/latest) release. Numbered releases are the stable ones.

## 🚀 Quick start (PC)

```bash
cd desktop
pip install -r requirements.txt pillow
python main.py
```

Create a profile, press **Add Movie**, type a title and press **Fill from OMDb**. To sign in with a cloud account instead (same movies as your phone), press **☁ Sign in with an account**.

## 🧩 How it fits together

```mermaid
flowchart LR
    subgraph devices["Your devices"]
      PC["🖥 PC app<br/>(Python · Tkinter)"]
      WEB["📱 Phone web app<br/>(iPhone · Android · browser)"]
      APK["🤖 Android APK<br/>(the web app in a wrapper)"]
      BOT["💬 Telegram bot"]
    end
    CLOUD[("☁️ Supabase<br/>accounts + your movies<br/>row-level security")]
    OMDB["🎞 OMDb<br/>details · posters"]

    PC <-->|sign in, sync| CLOUD
    WEB <-->|sign in, sync| CLOUD
    APK <-->|sign in, sync| CLOUD
    PC --> OMDB
    WEB --> OMDB
    BOT --> OMDB
    BOT -.->|reads and writes the PC collection| PC
```

- Each device saves your changes **locally first**, so everything is fast and works offline, then sends them to your account.
- The database itself refuses to show anyone else's rows: knowing the public key is not enough to read your movies. See [`docs/SAFETY.md`](docs/SAFETY.md).
- Cloud accounts are **optional**. Without them every profile simply lives on its own device.

## 📚 Documentation

| English | فارسی |
|---|---|
| [Cloud accounts](docs/CLOUD-ACCOUNTS.md) | [حساب ابری](docs/CLOUD-ACCOUNTS.fa.md) |
| [iPhone](docs/IPHONE.md) | [آیفون](docs/IPHONE.fa.md) |
| [Android](docs/ANDROID.md) | [اندروید](docs/ANDROID.fa.md) |
| [Moving your movies](docs/MOVING-DATA.md) | [انتقال فیلم‌ها](docs/MOVING-DATA.fa.md) |
| [What is public, what is secret](docs/SAFETY.md) | [چه چیزی عمومی است](docs/SAFETY.fa.md) |
| [PC app](desktop/README.md) *(both languages)* | |

## 🗂 Project layout

```
web/        the phone app: plain JavaScript, no build step           → published with GitHub Pages
desktop/    the PC app, the Telegram bot, the export script, and their tests (Python)
android/    a thin Android wrapper that turns web/ into an APK
supabase/   schema.sql: the database table and privacy rules for accounts
docs/       guides (English and Persian) and the images used on this page
.github/    automatic tests, website publishing, and the Latest build releases
```

## 🧪 Tests

```bash
cd desktop
python -m unittest discover -s tests
```

About 140 tests cover the PC app, cloud sync (against a pretend server), the bot, and the data rules.

## 🗺 Roadmap

- [x] Match list with posters when adding a movie (PC, phone, Telegram)
- [x] Cloud accounts shared by PC, Android and iPhone
- [x] Persian everywhere (phone app fully, PC text, bot)
- [ ] Right-to-left window layout for the PC app
- [ ] A shared OMDb lookup service, so nobody needs their own key
- [ ] Import from Letterboxd / IMDb exports

Ideas welcome: [open an issue](../../issues/new/choose).

## 🤝 Contributing

Small fixes and big ideas are both welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). Please never commit personal data or keys: [SAFETY](docs/SAFETY.md) explains what is public and what is secret. Security problems: [SECURITY.md](SECURITY.md).

## 📄 License

[MIT](LICENSE). Movie details and posters come from [OMDb](https://www.omdbapi.com/); this project is not affiliated with OMDb, IMDb, Rotten Tomatoes, Namava or Filimo.
