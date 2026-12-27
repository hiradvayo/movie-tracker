**English** · [فارسی](CLOUD-ACCOUNTS.fa.md)

# Cloud accounts (optional)

Without this, each phone keeps its own profiles and movies. With it, people **sign in with an email and
password and see the same movies on every device**. It uses [Supabase](https://supabase.com) (free plan is enough).
Plan on about 10 minutes, once.

## 1. Create the project

1. Create a free account at supabase.com and click **New project**. Pick any name and a strong database password
   (you will not need it again) and the region closest to you.
2. Wait about two minutes until the project is ready.

## 2. Create the table and the privacy rules

1. Open **SQL Editor → New query**.
2. Paste the whole of [`supabase/schema.sql`](../supabase/schema.sql) and press **Run**. It says "Success".

This is the important step: it makes every person able to see **only their own movies**.

## 3. Choose the sign-up behaviour

**Authentication → Sign In / Providers → Email**:

- **Confirm email**: leave it **on** to require people to confirm their address (recommended for a public app), or
  turn it **off** if the app is only for you and your family, so sign-up is instant.
- If your project is private to you, you can also switch **Allow new users to sign up** off after you have made
  your own account.

**Authentication → URL Configuration**: set **Site URL** to the address of your web app
(for example `https://YOURNAME.github.io/movie-tracker/`), so confirmation emails link back to it.

## 4. Copy two values

**Project Settings → API**:

- **Project URL** (looks like `https://abcdefgh.supabase.co`)
- **anon / public key** (a long text starting with `eyJ`)

⚠️ Never use the `service_role` key anywhere in this project. The two values above are meant to be public;
the rules from step 2 are what protect the data.

## 5. Give them to the app

- **Hosted web app (GitHub Pages):** repository **Settings → Secrets and variables → Actions → Variables → New
  repository variable**: `SUPABASE_URL` and `SUPABASE_ANON_KEY`. Then run the "Publish the web app" workflow again.
- **Working locally:** edit `web/js/config.js` and fill in `url` and `anonKey` (do not commit them if the repo is public).

Reload the app and it now opens on a **Sign in / Create an account** screen.

## The PC app

The PC app can sign in too (**☁ Sign in with an account** on its login screen) and then shows the same movies and posters as the phone.
It reads the same two public values from a `desktop/cloud_config.json` file (`{"url": "...", "anonKey": "..."}`) or from the environment variables
`MOVIE_TRACKER_SUPABASE_URL` and `MOVIE_TRACKER_SUPABASE_KEY`. The downloadable releases get that file automatically from the repository variables.
Each account has its own folder on the computer; PC-only profiles are untouched. The PC needs an internet connection to sign in.

## How it behaves

- Every change is saved on the device first, so the app is fast and works offline, then sent to the cloud.
  Changes made offline wait and are sent when the connection returns.
- Signing in on a new device downloads your movies.
- Logging out removes your movies from that device (they stay in your account).
- The Profile screen has **Sync now**, **Change password** and **Delete all my movies**.
- Poster pictures you took on the phone are stored with the movie; pictures from OMDb are stored as web addresses.

## Limits to know about

- Deleting the account itself must be done in the Supabase dashboard (**Authentication → Users**), because a
  public app is not allowed to delete accounts.
- If two devices change the same movie at nearly the same time, the last change wins.
- The free plan pauses a project after a week with no activity; open the dashboard and press **Restore**.
