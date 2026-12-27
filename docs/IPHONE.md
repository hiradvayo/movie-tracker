**English** · [فارسی](IPHONE.fa.md)

# Movie Tracker on iPhone

There is no App Store app. The phone app is a **web app** that you add to the Home Screen; it then opens full
screen like any other app, has its own icon and works offline. It is free and needs no Apple developer account.

## For people who just want to use it

1. Open the web app's address **in Safari** (not inside another app's browser).
2. Tap the **Share** button (a square with an arrow), scroll, tap **Add to Home Screen**, then **Add**.
3. Open it from the new icon.

> **Why the Home Screen matters:** iOS can delete the stored data of a website that is not used for about a week.
> An app on the Home Screen is not affected. For extra safety use **cloud accounts** (they keep a copy online)
> or the **Download movies.json** backup on the Profile screen.

## For the person publishing it (once)

1. Put this repository on GitHub (public repositories can use Pages for free).
2. **Settings → Pages → Build and deployment → Source: GitHub Actions.**
3. Push to `main` (or run **Actions → Publish the web app → Run workflow**).
4. Your app is at `https://YOURNAME.github.io/REPOSITORY/`. Send people that address.

Optional: turn on [cloud accounts](CLOUD-ACCOUNTS.md).

## Things that work differently on iPhone

- Safari has no "Install" button, so the app shows a short hint on the Profile screen until it is on the Home Screen.
- "Download movies.json" saves through Safari's download list (Files app → Downloads).
- To import, **Add movies from a file** opens the Files picker.
