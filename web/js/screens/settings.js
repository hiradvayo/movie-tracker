// Profile, OMDb key, backup, password, and log out.
import { h, dateOnly } from "../util.js";
import { t, getLang, setLang, LANGUAGES } from "../i18n.js";
import { avatar, formDialog, toast, confirmDialog } from "../ui.js";
import { forExport, forBackup, parseImport, titleKey } from "../movies.js";
import { state, addMovie, updateMovie } from "../state.js";
import { findPosterUrl, downloadPoster, LOOKUP_MESSAGES } from "../omdb.js";
import * as store from "../store.js";
import * as cloud from "../cloud.js";
import * as sync from "../sync.js";
import { tabShell, go } from "../shell.js";
import { chips } from "../ui.js";
import { THEMES, getTheme, setTheme } from "../theme.js";

export const APP_VERSION = "1.5.1";

export function renderSettings(root, { onLogout }) {
  const profile = state.profile;

  // ---- OMDb key
  const keyInput = h("input", {
    class: "input", value: store.settings.ownKey, autocomplete: "off", autocapitalize: "off",
    spellcheck: "false", "aria-label": t("OMDb API key"), placeholder: store.settings.omdbKey ? t("Built-in key in use") : t("Paste your key here"),
  });
  const keyCard = h("section", { class: "settings-card" },
    h("h3", {}, t("OMDb key")),
    h("p", {}, t("Used by \"Fill from OMDb\" and for posters. A shared key is built into the app; if lookups ever stop working, or you want your own allowance, save your own. It is free: "),
      h("a", { href: "https://www.omdbapi.com/apikey.aspx", target: "_blank", rel: "noopener noreferrer" }, t("get a key at omdbapi.com")),
      t(". It is kept on this phone only.")),
    keyInput,
    h("button", { type: "button", class: "btn block", style: { marginTop: "10px" }, onclick: () => {
      store.settings.omdbKey = keyInput.value;
      toast(keyInput.value.trim() ? t("Key saved") : t("Using the built-in key"));
    } }, t("Save key"))
  );

  // ---- posters for movies that have none (for example after importing from the PC)
  const posterNote = h("p", { class: "hint", role: "status" });
  const posterButton = h("button", { type: "button", class: "btn block", onclick: () => fetchPosters() }, t("Get missing posters"));
  let fetching = false;

  async function fetchPosters() {
    if (fetching) return;
    const todo = state.movies.filter((movie) => !movie.Poster);
    if (!todo.length) { posterNote.textContent = t("Every movie already has a poster."); return; }

    fetching = true;
    posterButton.disabled = true;
    let found = 0;
    let missing = 0;
    let stopped = "";

    try {
      for (const [index, movie] of todo.entries()) {
        posterNote.textContent = t("Looking for posters... {done} of {total}", { done: index + 1, total: todo.length });

        const result = await findPosterUrl(movie.Title, movie.Year, store.settings.omdbKey);

        if (result.status === "ok") {
          const picture = await downloadPoster(result.url);
          if (picture && !(await updateMovie(movie.Title, { ...state.movies.find((m) => m.Title === movie.Title), Poster: picture }))) { found += 1; continue; }
          missing += 1;
        } else if (result.status === "notfound" || result.status === "nopicture") {
          missing += 1;
        } else {
          stopped = LOOKUP_MESSAGES[result.status] || LOOKUP_MESSAGES.error;   // key, internet or server problem: stop here
          break;
        }
      }
    } finally {
      fetching = false;
      posterButton.disabled = false;
    }

    posterNote.textContent = t(found === 1 ? "Added {n} poster" : "Added {n} posters", { n: found }) + (missing ? t(", none found for {n}", { n: missing }) : "") + "." + (stopped ? " " + t("Stopped: {reason}", { reason: stopped }) : "");
    if (found) toast(t(found === 1 ? "{n} poster added" : "{n} posters added", { n: found }));
  }

  const posterCard = h("section", { class: "settings-card" },
    h("h3", {}, t("Posters")),
    h("p", {}, t("Finds and saves a poster for every movie that has none. It uses your OMDb key and your internet connection, and can take a minute for a long list.")),
    posterButton,
    posterNote
  );

  // ---- backup
  const backupCard = h("section", { class: "settings-card" },
    h("h3", {}, t("Back up my movies")),
    h("p", {}, t("movies.json is the same format as the PC app but cannot hold pictures. The backup with posters keeps every poster too, and can be added back here on any device.")),
    h("button", { type: "button", class: "btn primary block", onclick: () => saveFile("movie-tracker-with-posters.json", state.movies.map(forBackup)) }, t("Backup with posters")),
    h("button", { type: "button", class: "btn block", onclick: () => saveFile("movies.json", state.movies.map(forExport)) }, t("Download movies.json (no pictures)"))
  );

  function saveFile(fileName, list) {
    const data = JSON.stringify(list, null, 2);

    // Inside the Android app, use the phone's own "save as" dialog.
    if (window.AndroidBridge && typeof window.AndroidBridge.saveText === "function") {
      window.AndroidBridge.saveText(fileName, "application/json", data);
      return;
    }

    const url = URL.createObjectURL(new Blob([data], { type: "application/json" }));
    const link = h("a", { href: url, download: fileName });
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
    toast(t("{file} saved", { file: fileName }));
  }

  // ---- restore / import
  const fileInput = h("input", { type: "file", accept: ".json,application/json,text/plain", hidden: true });
  const importNote = h("p", { class: "hint", role: "status" });

  fileInput.addEventListener("change", async () => {
    const file = fileInput.files && fileInput.files[0];
    fileInput.value = "";
    if (!file) return;

    importNote.textContent = "";
    const parsed = parseImport(await file.text(), state.movies.map((movie) => titleKey(movie.Title)));
    if (parsed.error) { importNote.textContent = parsed.error; return; }

    const { fresh, duplicates, invalid } = parsed;
    if (!fresh.length) {
      importNote.textContent = t("Nothing new to add. {n} already in your library", { n: duplicates }) + (invalid ? t(", {n} unusable.", { n: invalid }) : ".");
      return;
    }

    const extra = [duplicates ? t("{n} already here will be skipped", { n: duplicates }) : "", invalid ? t("{n} unusable will be skipped", { n: invalid }) : ""].filter(Boolean).join("; ");
    const yes = await confirmDialog(t("Add these movies?"), t(fresh.length === 1 ? "{n} new movie will be added to '{name}'. Nothing you already have is changed or removed." : "{n} new movies will be added to '{name}'. Nothing you already have is changed or removed.", { n: fresh.length, name: profile.name }) + (extra ? ` (${extra}.)` : ""), { confirmText: t("Add them") });
    if (!yes) return;

    let added = 0;
    for (const movie of fresh) {
      if (!(await addMovie(movie))) added += 1;
    }
    importNote.textContent = t(added === 1 ? "Added {n} movie." : "Added {n} movies.", { n: added });
    toast(t(added === 1 ? "Added {n} movie" : "Added {n} movies", { n: added }));

    // A plain movies.json has no pictures: look the missing ones up straight away.
    if (state.movies.some((movie) => !movie.Poster)) {
      if (store.settings.omdbKey) await fetchPosters();
      else importNote.textContent += " " + t("Some movies have no poster. Save your OMDb key below, then press Get missing posters.");
    }
  });

  const importCard = h("section", { class: "settings-card" },
    h("h3", {}, t("Add movies from a file")),
    h("p", {}, t("Choose a file to add its movies to this profile: a backup with posters, a file made by the PC's export_for_phone.py (keeps posters), or a plain movies.json (posters are then looked up on OMDb for you). Movies you already have are never changed or replaced.")),
    h("button", { type: "button", class: "btn primary block", onclick: () => fileInput.click() }, t("Choose movies.json")),
    fileInput,
    importNote
  );

  // ---- iPhone / iPad: Safari has no install button, so explain the two taps
  const isApple = /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  const isInstalled = window.navigator.standalone === true || window.matchMedia("(display-mode: standalone)").matches;
  const appleCard = h("section", { class: "settings-card", hidden: !(isApple && !isInstalled) },
    h("h3", {}, t("Add to your Home Screen")),
    h("p", {}, t("In Safari, tap the Share button (the square with an arrow), then \"Add to Home Screen\". Movie Tracker then opens like any other app, and your phone keeps its data safe.")),
  );

  // ---- install
  const installCard = h("section", { class: "settings-card", hidden: !state.installEvent },
    h("h3", {}, t("Install the app")),
    h("p", {}, t("Add Movie Tracker to your home screen so it opens like any other app.")),
    h("button", { type: "button", class: "btn primary block", onclick: async () => {
      const event = state.installEvent;
      if (!event) return;
      event.prompt();
      await event.userChoice;
      state.installEvent = null;
      installCard.hidden = true;
    } }, t("Install"))
  );

  // ---- account
  const describeSync = () => {
    const waiting = sync.pendingCount(profile.id);
    if (waiting) return t(waiting === 1 ? "{n} change waiting to be sent. It is sent as soon as you are online." : "{n} changes waiting to be sent. They are sent as soon as you are online.", { n: waiting });
    if (sync.syncStatus.error) return t("Last problem: {error}", { error: sync.syncStatus.error });
    const stamp = sync.lastSynced();
    return stamp ? t("Everything is saved to your account. Last checked {date}.", { date: dateOnly(stamp) }) : t("Your movies are saved to your account.");
  };
  const syncLine = h("p", { class: "hint", role: "status", style: { marginTop: "10px" } }, describeSync());

  async function doSync() {
    syncLine.textContent = t("Syncing...");
    const done = await sync.syncNow(profile.id);
    if (done) state.movies = await store.loadMovies(profile.id);
    syncLine.textContent = done ? describeSync() : (sync.pendingCount(profile.id) ? describeSync() : t("Could not reach the server. Your movies are safe on this device."));
  }

  const accountCard = h("section", { class: "settings-card" },
    h("div", { class: "profile-line" },
      avatar(profile.name, 52),
      h("div", {}, h("strong", { style: { overflowWrap: "anywhere" } }, profile.name),
        h("small", {}, profile.cloud ? t("Cloud account") : t("Created {date}", { date: profile.created ? dateOnly(profile.created) : t("on this device") })))
    ),
    profile.cloud ? syncLine : null,
    h("div", { style: { height: "14px" } }),
    profile.cloud ? h("button", { type: "button", class: "btn block", onclick: doSync }, t("Sync now")) : null,
    h("button", { type: "button", class: "btn block", onclick: () => formDialog(
      t("Change password"), "", profile.cloud
        ? [["next", t("New password (at least {n} characters)", { n: cloud.MIN_PASSWORD_LENGTH })], ["again", t("Confirm new password")]]
        : [["old", t("Current password")], ["next", t("New password (at least {n} characters)", { n: 4 })], ["again", t("Confirm new password")]],
      t("Save"), async (values) => {
        if (values.next !== values.again) return t("The new passwords do not match.");
        try {
          if (profile.cloud) await cloud.changePassword(values.next);
          else await store.changePassword(profile.id, values.old, values.next);
        } catch (error) { return error.message; }
        toast(t("Password changed"));
        return "";
      }
    ) }, t("Change password")),
    h("button", { type: "button", class: "btn block", onclick: onLogout }, t("Switch profile / log out")),
    profile.cloud ? h("button", { type: "button", class: "btn danger block", onclick: () => formDialog(
      t("Delete my movies"), t("This permanently deletes every movie saved in your account, on all your devices, and signs you out. The account itself stays, so you can start again. Type DELETE to confirm."),
      [["word", t("Type DELETE")]], t("Delete everything"), async (values) => {
        if (values.word.trim() !== "DELETE") return t("Type DELETE in capital letters to confirm.");
        try {
          await cloud.deleteAllMovies();
          await store.clearMovies(profile.id);
        } catch (error) { return error.message; }
        toast(t("All movies deleted"));
        onLogout();
        return "";
      }, { danger: true }
    ) }, t("Delete all my movies")) : h("button", { type: "button", class: "btn danger block", onclick: () => formDialog(
      t("Delete profile"), t("This permanently deletes '{name}' and all of its movies from this phone. Type the password to confirm.", { name: profile.name }),
      [["password", t("Password")]], t("Delete"), async (values) => {
        try { await store.deleteProfile(profile.id, values.password); }
        catch (error) { return error.message; }
        toast(t("Profile deleted"));
        onLogout();
        return "";
      }, { danger: true }
    ) }, t("Delete this profile"))
  );

  // ---- language (the page reloads so every screen is drawn in the new language)
  const languageCard = h("section", { class: "settings-card" },
    h("h3", {}, t("Language")),
    chips(LANGUAGES, getLang(), (value) => { if (value !== getLang()) setLang(value); })
  );

  // ---- appearance
  const themeCard = h("section", { class: "settings-card" },
    h("h3", {}, t("Appearance")),
    chips(THEMES, getTheme(), (value) => setTheme(value))
  );

  // ---- help
  const helpCard = h("section", { class: "settings-card" },
    h("h3", {}, t("Help")),
    h("p", {}, t("A short guide to everything in the app, in English and فارسی.")),
    h("button", { type: "button", class: "btn primary block", onclick: () => go("/help") }, t("How to use Movie Tracker"))
  );

  const about = h("p", { class: "hint", style: { textAlign: "center" } }, t("Movie Tracker · version {v}", { v: APP_VERSION }));

  tabShell(root, "settings", [
    h("header", { class: "pagebar", style: { paddingInlineStart: "16px" } }, h("h1", {}, t("👤  Profile"))),
    h("div", { class: "scroll" }, h("div", { class: "page" }, accountCard, languageCard, themeCard, helpCard, keyCard, importCard, posterCard, backupCard, installCard, appleCard, about)),
  ]);
}

