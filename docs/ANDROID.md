**English** · [فارسی](ANDROID.fa.md)

# Movie Tracker on Android

Two ways, same app:

1. **Web app (easiest):** open the web app's address in Chrome, then menu → **Install app** / **Add to Home screen**.
2. **APK:** a real installable file built by GitHub Actions.

## Building the APK

1. Add the four signing secrets below (once).
2. Publish a release by pushing a version tag: `git tag v1.1.1 && git push origin v1.1.1`. The **Release** workflow builds
   everything and attaches `MovieTracker-v1.1.1.apk`.
3. Open **Releases** on the repository, download the `.apk` on your phone, and allow installing from your browser when Android asks.

Without the secrets the release still contains the PC app and the web app, but no APK, on purpose.

### Keeping your data when you update

Android only installs a new version **over** the old one (keeping its movies) if both are signed with the **same
key**. If you already have a key, use it (never make a second one). Otherwise create one once, and give it to the workflow as repository **secrets**:

```bash
keytool -genkeypair -v -keystore movietracker.jks -alias movietracker -keyalg RSA -keysize 2048 -validity 10000
base64 -i movietracker.jks        # paste the output into the secret below
```

| Secret | Value |
|---|---|
| `ANDROID_KEYSTORE_BASE64` | the base64 text above |
| `ANDROID_KEYSTORE_PASSWORD` | the keystore password |
| `ANDROID_KEY_ALIAS` | `movietracker` |
| `ANDROID_KEY_PASSWORD` | the key password |

**Keep a backup of `movietracker.jks` somewhere private and never commit it.** If you lose it, you can still build
new APKs, but you must uninstall the old app first, which erases its on-phone data (back up with
**Download movies.json** first, or use [cloud accounts](CLOUD-ACCOUNTS.md)).

Raise `versionCode` in `android/app/build.gradle` for every release; Android refuses a new APK whose number is not higher.

If Android says the app "can't be installed" over your existing one, the installed copy has a higher `versionCode` than the APK. Raise `versionCode` in `android/app/build.gradle` above the installed one, then publish a new release.
