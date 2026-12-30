# Movie Tracker for PC / برنامه‌ی کامپیوتر

**English** below · **فارسی** در ادامه

---

## English

A dark-themed desktop app (Python + Tkinter) to keep your movies and series: posters, ratings, status, and "watch on" buttons.
It works on macOS, Windows and Linux.

### Install and run (3 steps)

1. Install **Python 3.10 or newer** from python.org (on Windows tick "Add Python to PATH").
2. Open a terminal in this folder and run:
   ```bash
   pip install -r requirements.txt pillow
   ```
3. Start the app:
   ```bash
   python main.py        # on Mac/Linux you may need: python3 main.py
   ```

### Language

The login screen has **English | فارسی** at the bottom. You can also switch from the profile menu (top right); the app then returns to the login screen in the new language.

### Help

A short welcome tour appears the first time. **❔ Help** (bottom of the login screen, or the menu with your name) explains every screen, in either language.

### First start

- Create a **profile** (a name and a password). Every profile has its own movies, stored in your user folder
  (`~/Library/Application Support/MovieTracker` on Mac, `%APPDATA%\MovieTracker` on Windows).
- Press **Add Movie**, type a title, press **Fill from OMDb**, and pick the right match from the list with posters.
- Click a poster to see the movie: ratings, status, and buttons that search Namava and Filimo.
- **Tags** (in Add/Edit) make your own lists; they appear under **Filter**. **Stats → Year in review** sums up a year.

### Sign in with an account (optional)

If your download has cloud accounts set up, the login screen shows **☁ Sign in with an account**. Sign in (or create an account) with an
email and password and you get the same movies, posters included, as on your phone. Changes you make are sent automatically, and
changes made while you are offline are sent the next time you sign in. Profiles that live only on this computer keep working as before.
To enable it yourself, see `docs/CLOUD-ACCOUNTS.md`.

### The OMDb key (for lookups and posters)

A key may already be built into your download. If lookups fail, get a free key at https://www.omdbapi.com/apikey.aspx and start the app with it:

```bash
export OMDB_API_KEY=your_key        # Windows PowerShell:  $env:OMDB_API_KEY = "your_key"
python main.py
```

### Move your movies to the phone app

```bash
python export_for_phone.py --profile YourProfileName
```

This writes `movie-tracker-with-posters.json` (movies **and** poster pictures). On the phone: Profile → *Add movies from a file*.
More: `docs/MOVING-DATA.md` in the repository.

### Telegram bot (optional)

When you add a movie, the bot shows the matches as a poster album with a numbered list; tap the right number. 
`bot.py` lets you look at and add to your collection from Telegram. Put your bot token only in the environment variable
`TELEGRAM_BOT_TOKEN` (never in a file), then run `python bot.py`. The bot can write only while this app is closed.

### Tests

```bash
python -m unittest discover -s tests
```

---

<div dir="rtl">

## فارسی

برنامه‌ی دسکتاپ با پوسته‌ی تیره (پایتون + Tkinter) برای نگه‌داری فیلم‌ها و سریال‌ها: پوستر، امتیاز، وضعیت و دکمه‌های «تماشا در».
روی macOS، ویندوز و لینوکس کار می‌کند.

### نصب و اجرا (۳ مرحله)

۱. **Python نسخه‌ی ۳٫۱۰ یا بالاتر** را از python.org نصب کنید (در ویندوز گزینه‌ی «Add Python to PATH» را تیک بزنید).
۲. در همین پوشه یک ترمینال باز کنید و بزنید:
```bash
pip install -r requirements.txt pillow
```
۳. برنامه را اجرا کنید:
```bash
python main.py        # در مک/لینوکس شاید لازم باشد: python3 main.py
```

### زبان

پایین صفحه‌ی ورود **English | فارسی** هست. از منوی پروفایل (بالا سمت راست) هم می‌توانید عوض کنید؛ برنامه با زبان جدید به صفحه‌ی ورود برمی‌گردد.

### راهنما

بار اول یک معرفی کوتاه نمایش داده می‌شود. «❔ راهنما» (پایین صفحه‌ی ورود، یا منوی نام شما) همه‌ی صفحه‌ها را به هر دو زبان توضیح می‌دهد.

### اولین اجرا

- یک **پروفایل** بسازید (نام و رمز عبور). هر پروفایل فیلم‌های جداگانه‌ی خودش را در پوشه‌ی کاربری شما دارد
  (در مک `~/Library/Application Support/MovieTracker` و در ویندوز `%APPDATA%\MovieTracker`).
- «Add Movie» را بزنید، نام فیلم را بنویسید، «Fill from OMDb» را بزنید و فیلم درست را از فهرستِ همراه با پوستر انتخاب کنید.
- روی پوستر بزنید تا صفحه‌ی فیلم باز شود: امتیازها، وضعیت و دکمه‌هایی که نماوا و فیلیمو را جستجو می‌کنند.
- **برچسب‌ها** (در افزودن/ویرایش) فهرست‌های خودتان را می‌سازند و زیر «فیلتر» دیده می‌شوند. «آمار ← مرور سال» یک سال را جمع‌بندی می‌کند.

### ورود با حساب کاربری (اختیاری)

اگر دانلود شما حساب ابری را فعال دارد، صفحه‌ی ورود دکمه‌ی **☁ Sign in with an account** را نشان می‌دهد. با ایمیل و رمز عبور وارد شوید (یا حساب بسازید)
تا همان فیلم‌ها، با پوسترها، را که روی گوشی دارید ببینید. تغییرات شما خودکار ارسال می‌شوند و تغییراتِ بدون اینترنت دفعه‌ی بعد که وارد شوید ارسال می‌شوند.
پروفایل‌هایی که فقط روی همین کامپیوتر هستند مثل قبل کار می‌کنند. برای فعال کردن آن: `docs/CLOUD-ACCOUNTS.fa.md`.

### کلید OMDb (برای جستجو و پوستر)

ممکن است کلید در همین دانلود گذاشته شده باشد. اگر جستجو کار نکرد، یک کلید رایگان از https://www.omdbapi.com/apikey.aspx بگیرید و برنامه را با آن اجرا کنید:

```bash
export OMDB_API_KEY=کلید_شما        # در ویندوز PowerShell:  $env:OMDB_API_KEY = "کلید_شما"
python main.py
```

### انتقال فیلم‌ها به برنامه‌ی گوشی

```bash
python export_for_phone.py --profile نامِ_پروفایل
```

فایل `movie-tracker-with-posters.json` (فیلم‌ها **و** تصویر پوسترها) ساخته می‌شود. روی گوشی: پروفایل ← «افزودن فیلم از فایل».
جزئیات بیشتر: `docs/MOVING-DATA.fa.md` در مخزن.

### ربات تلگرام (اختیاری)

`bot.py` اجازه می‌دهد مجموعه‌تان را از تلگرام ببینید یا به آن اضافه کنید. توکن ربات را فقط در متغیر محیطی
`TELEGRAM_BOT_TOKEN` بگذارید (هرگز در فایل) و `python bot.py` را اجرا کنید. ربات فقط وقتی می‌تواند بنویسد که این برنامه بسته باشد.

### آزمون‌ها

```bash
python -m unittest discover -s tests
```

</div>
