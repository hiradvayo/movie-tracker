// Start-up and screen routing.
import { state, startSession, endSession } from "./state.js";
import * as store from "./store.js";
import { renderLogin, cloudProfile } from "./screens/login.js";
import * as cloud from "./cloud.js";
import * as sync from "./sync.js";
import { renderLibrary } from "./screens/library.js";
import { renderDetail } from "./screens/detail.js";
import { renderForm } from "./screens/form.js";
import { renderStats } from "./screens/stats.js";
import { renderReview } from "./screens/review.js";
import { renderSettings } from "./screens/settings.js";
import { renderHelp } from "./screens/help.js";
import { t } from "./i18n.js";
import "./theme.js";
import { maybeShowTour } from "./tour.js";
import { replace } from "./shell.js";

const root = document.getElementById("app");

/** "#/movie/Heat" -> ["movie", "Heat"] */
function parseRoute() {
  const path = location.hash.replace(/^#\/?/, "");
  const [name = "", ...rest] = path.split("/");
  let argument = rest.join("/");
  try { argument = decodeURIComponent(argument); } catch { /* keep it as typed */ }
  return [name, argument];
}

function showLogin() {
  renderLogin(root, async (profile) => {
    await startSession(profile);
    history.replaceState(null, "", "#/"); // start on the library, without a second render
    route();
  });
}

async function logout() {
  const profile = state.profile;
  endSession();

  if (profile && profile.cloud) {
    // send anything still waiting, then forget this account on the device
    const sent = await sync.flush(profile.id).catch(() => false);
    await cloud.signOut();
    if (sent) await store.clearMovies(profile.id).catch(() => {});
  }

  showLogin();
}

async function openCloudSession(user, online) {
  if (online) await sync.syncNow(user.id);
  await startSession(cloudProfile(user));
  history.replaceState(null, "", "#/");
  route();
}

/** Pick up changes made on another device, without disturbing a screen being edited. */
async function refreshFromCloud() {
  if (!state.profile || !state.profile.cloud) return;
  const before = JSON.stringify(state.movies);
  if (!(await sync.syncNow(state.profile.id))) return;

  state.movies = await store.loadMovies(state.profile.id);
  const [name] = parseRoute();
  if (JSON.stringify(state.movies) !== before && (name === "" || name === "stats")) route();
}

function route() {
  const [name, argument] = parseRoute();
  if (name === "help") return renderHelp(root);   // readable without signing in
  if (!state.profile) return showLogin();

  switch (name) {
    case "":        return renderLibrary(root);
    case "stats":   return renderStats(root);
    case "review":  return renderReview(root);
    case "settings": return renderSettings(root, { onLogout: logout });
    case "help":    return renderHelp(root);
    case "movie":   return renderDetail(root, argument);
    case "add":     return renderForm(root, "add");
    case "edit":    return renderForm(root, "edit", argument);
    default:        return replace("/");
  }
}

async function boot() {
  maybeShowTour();
  window.addEventListener("hashchange", route);
  window.addEventListener("online", refreshFromCloud);
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") refreshFromCloud(); });

  // "Install app" button (Chrome on Android offers this when the app qualifies)
  window.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault();
    state.installEvent = event;
  });

  // the app works offline once this has run once
  // (not needed inside the Android app, which carries its files with it)
  // Ask the phone not to clear this app's data when it is short on space.
  if (navigator.storage && navigator.storage.persist) navigator.storage.persist().catch(() => {});

  if ("serviceWorker" in navigator && !window.AndroidBridge) {
    navigator.serviceWorker.register("./sw.js").catch(() => { /* optional: the app still works online */ });
  }

  // cloud account: stay signed in on this device until "log out"
  if (cloud.enabled && cloud.hasSession()) {
    try {
      const user = await cloud.restore();
      if (user) return openCloudSession(user, true);
    } catch (error) {
      // offline: open the copy saved on this device
      const user = cloud.currentUser();
      if (user && error.offline) return openCloudSession(user, false);
    }
  }

  // stay logged in while the app is open (a full close asks for the password again)
  const remembered = store.session.profileId;
  if (remembered) {
    const people = await store.listProfiles();
    const profile = people.find((p) => p.id === remembered);
    if (profile) {
      await startSession(profile);
      return route();
    }
    store.session.profileId = "";
  }

  showLogin();
}

boot();
