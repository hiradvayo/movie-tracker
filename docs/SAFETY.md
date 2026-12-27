**English** · [فارسی](SAFETY.fa.md)

# What is public, what is secret

| Item | In this repository? | Notes |
|---|---|---|
| Source code | ✅ public | that is the point |
| Your movies (`movies.json`), posters, profiles | ❌ never | blocked by `.gitignore`; `desktop/movies.sample.json` is made-up sample data |
| OMDb API key | ❌ never | each person uses their own free key (`OMDB_API_KEY` on the PC, Profile screen on the phone) |
| Telegram bot token | ❌ never | read from the `TELEGRAM_BOT_TOKEN` environment variable only |
| Android signing key | ❌ never | stored as GitHub *secrets*, see [ANDROID.md](ANDROID.md) |
| Supabase URL + anon key | ⚠️ not in the code | added at publish time from repository *variables*. They are public values by design (every visitor's browser receives them) |
| Supabase `service_role` key | ❌ never | would bypass all privacy rules; this project never needs it |

## How cloud accounts protect your movies

- Passwords are handled by Supabase (hashed on their servers); the app never stores or sees them after sign-in.
- The `movies` table has **row-level security**: the database itself refuses to show or change any row whose
  `user_id` is not the signed-in person. Knowing the public key is not enough to read anyone's movies.
- Each device keeps a copy of the signed-in person's movies and removes it again on log out.

## If you ever commit a secret by accident

Treat it as leaked: revoke or rotate it first (new Telegram token via @BotFather, new OMDb key, new signing key),
then remove it from the code. Deleting the file in a later commit does not remove it from history.
