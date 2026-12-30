// The app's shared state: who is logged in and their movies.
import * as store from "./store.js";
import * as sync from "./sync.js";
import { t } from "./i18n.js";
import { check, normalize, tidy, titleKey } from "./movies.js";

export const state = {
  profile: null,
  movies: [],
  ui: { query: "", filter: "All", sort: "(A-Z)", tag: "", scroll: 0 },
  installEvent: null,
};

export async function startSession(profile) {
  state.profile = profile;
  store.session.profileId = profile.id;
  state.movies = await store.loadMovies(profile.id);
  state.ui = { query: "", filter: "All", sort: "(A-Z)", tag: "", scroll: 0 };
}

export function endSession() {
  state.profile = null;
  state.movies = [];
  store.session.profileId = "";
}

export function findMovie(title) {
  const key = titleKey(title);
  return state.movies.find((movie) => titleKey(movie.Title) === key) || null;
}

/** Cloud accounts only: queue the change and send it in the background. */
function push(change) {
  if (!state.profile || !state.profile.cloud) return;
  sync.record(state.profile.id, change);
  sync.flush(state.profile.id).catch(() => {});
}

const message = (error) => (error instanceof store.StoreError ? error.message : t("Could not save. Please try again."));

/** Add a movie. Returns "" on success, otherwise a message to show. */
export async function addMovie(input) {
  const movie = tidy(input);
  const problem = check(movie, new Set(state.movies.map((m) => titleKey(m.Title))));
  if (problem) return problem;

  try {
    await store.saveMovie(state.profile.id, movie);
  } catch (error) {
    return message(error);
  }

  state.movies.push(movie);
  push({ put: movie });
  return "";
}

/** Save changes to an existing movie (found by its old title). */
export async function updateMovie(previousTitle, input) {
  const movie = tidy(input);
  const previous = titleKey(previousTitle);
  const others = new Set(state.movies.map((m) => titleKey(m.Title)).filter((key) => key !== previous));
  const problem = check(movie, others);
  if (problem) return problem;

  try {
    await store.saveMovie(state.profile.id, movie, previousTitle);
  } catch (error) {
    return message(error);
  }

  const index = state.movies.findIndex((m) => titleKey(m.Title) === previous);
  if (index >= 0) state.movies[index] = movie;
  else state.movies.push(movie);
  push({ put: movie, remove: previousTitle });
  return "";
}

export async function removeMovie(title) {
  await store.deleteMovie(state.profile.id, title);
  const key = titleKey(title);
  state.movies = state.movies.filter((m) => titleKey(m.Title) !== key);
  push({ remove: title });
}

export async function toggleFavorite(title) {
  const movie = findMovie(title);
  if (!movie) return false;

  const changed = normalize({ ...movie, Favorite: !movie.Favorite });
  await store.saveMovie(state.profile.id, changed, movie.Title);
  Object.assign(movie, changed);
  push({ put: movie });
  return changed.Favorite;
}
