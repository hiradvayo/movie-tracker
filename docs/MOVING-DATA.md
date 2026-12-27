**English** · [فارسی](MOVING-DATA.fa.md)

# Moving your movies between devices

The easiest way is [cloud accounts](CLOUD-ACCOUNTS.md): sign in and everything, posters included, is there.
Without cloud accounts, use files.

| From → to | How | Posters |
|---|---|---|
| **PC → phone** | `cd desktop && python3 export_for_phone.py --profile YourName`, then on the phone: Profile → *Add movies from a file* → `movie-tracker-with-posters.json` | ✅ included |
| **PC → phone** (no script) | Profile → *Add movies from a file* → the PC's `movies.json` | looked up on OMDb automatically (needs your OMDb key) |
| **phone → phone** | Profile → *Backup with posters*, then *Add movies from a file* on the other phone | ✅ included |
| **phone → PC** | Profile → *Download movies.json (no pictures)*, copy it into the PC app's profile folder | ❌ the PC downloads posters again with *Fill from OMDb* |

Why a plain `movies.json` has no pictures: it stores only each poster's *file name*. The pictures themselves are separate files
in the `posters` folder, so a single JSON file cannot carry them.

`export_for_phone.py` options: `--profile NAME` (one of the app's profiles), `--folder PATH` (a folder with `movies.json`),
`--out FILE`. It only reads your data; it never changes `movies.json`.
