# Changelog

## 1.5.1
- **Search finds new titles**: with a common name (such as *The Body*) this year's film or series is now on the first page, and you can type the year after the name
- **Persian keeps the same layout** as English; only the text reads right to left (PC and phone)

## 1.5.0
- **Lists with tags**: give a movie tags such as *Weekend* or *Family* and open that list with one tap (PC, phone, bot)
- **Watched on**: the date is filled in when you mark something *Saw*, and you can edit it
- **Year in review** (phone and PC): totals, hours, top rated, favorite genres, month by month. The phone saves it as a picture; the PC saves it as a web page
- **Light theme** for the phone app (Auto / Light / Dark, on the Profile screen)
- **Welcome tour** on first launch and, on the PC, a **Help window**, both in English and فارسی
- The PC window was mirrored in Persian (undone in 1.5.1)

## 1.4.0
- **PC app in Persian**: pick English or فارسی on the login screen (or in the profile menu). All screens, messages and genre names are translated; the window layout stays left to right
- **Telegram bot**: adding a movie now shows the matches as a poster album with a numbered list, like the apps do (and a title that already exists gets its year added)
- **Surprise me** on the phone app (🎲): a random movie from your Later list, with Pick another / Open
- A redesigned GitHub page: banner, screenshots (English and Persian), diagram, roadmap

## 1.3.0
- **The PC app can sign in with a cloud account** (☁ on the login screen): same movies and posters as the phone, changes sent automatically, offline changes sent later
- **Automatic downloads**: every push to `main` that changes the apps builds the PC zip, the web zip and the Android APK and replaces the rolling **Latest build** release, so nothing waits for a manual release. Numbered releases (`v*` tags) still work
- Each automatic APK has a higher version number than the last, so it always installs over the previous one

## 1.2.0
- **Persian (فارسی) in the phone app**: a language switch on the login and Profile screens, full right-to-left layout, Persian genre names and messages
- **Built-in help guide** in English and Persian (Profile → Help, or the Help link on the login screen, no account needed)
- Documentation in both languages: `README.fa.md` and `docs/*.fa.md`; `desktop/README.md` is bilingual and ships inside the PC download

## 1.1.3
- A default OMDb key can be built into releases (repository variable `OMDB_API_KEY`), so "Fill from OMDb" and posters work with no setup. People can still save their own key (phone: Profile screen; PC: `OMDB_API_KEY` environment variable), which takes priority. The key is never stored in this repository's source code

## 1.1.2
- **Posters now travel with your data.** A plain `movies.json` only holds poster file names, so importing it showed no pictures. Now:
  - after importing a plain `movies.json`, missing posters are looked up on OMDb automatically (needs your free OMDb key)
  - **Backup with posters** on the Profile screen saves a file that contains the pictures; adding it back restores them
  - new PC script `desktop/export_for_phone.py` packs your collection and its poster pictures into one file for the phone

## 1.1.1
- **Get missing posters** on the Profile screen: finds and saves posters for movies that have none (for example after importing a `movies.json` from the PC)
- Releases are built automatically from version tags: PC app, web app and (with a signing key) the Android APK

## 1.1.0
- Cloud accounts (optional, Supabase): sign in with email and password, movies follow you to every device, offline changes are sent later
- iPhone support: Home Screen app, safe areas, install hint
- Import movies from a `movies.json` file on the phone
- Fill from OMDb now lists every match with posters so you can pick the right one; same-name titles get the year added
- Public repository: code only, CI for tests, website publishing and APK building

## 1.0.x
- Desktop app: profiles, redesigned add/edit windows, half-star ratings, watch links (Namava, Filimo)
- Telegram bot connected to the collection
- Android phone app (web app and APK)
