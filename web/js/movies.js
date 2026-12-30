// The movie rules: the same fields and checks as the desktop app.
import { normalizeDigits, sortNumber } from "./util.js";
import { t } from "./i18n.js";

export const SCHEMA_KEYS = [
  "Title", "Movie_type", "IMDB", "Rotten Tomatoes", "Personal Rating", "Genre",
  "Year", "status", "Runtime", "Director", "Favorite", "Poster", "season", "episode",
  "Watched", "Tags",   // optional: the day it was watched (2026-12-31) and your own lists, "Weekend, Family"
];

export const STATUSES = ["Saw", "Watching", "Later", "Dropped"];
export const STATUS_LABELS = {
  Saw: t("✅ Saw"), Watching: t("▶ Watching"), Later: t("⏰ Later"), Dropped: t("⏹ Dropped"),
};
export const TYPE_LABELS = { movie: t("Movie"), series: t("Series"), Other: t("Other") };

/** The plain name of a status ("Saw" -> "Seen"), for small labels. */
export const statusName = (status) => t(status);

/** Two titles are "the same" when they match ignoring case and outer spaces. */
export function titleKey(title) {
  return String(title ?? "").trim().toLowerCase();
}

export function emptyMovie() {
  return {
    Title: "", Movie_type: "movie", IMDB: "", "Rotten Tomatoes": "",
    "Personal Rating": "0.0", Genre: "", Year: "", status: "Later", Runtime: "",
    Director: "", Favorite: false, Poster: "", season: "", episode: "",
    Watched: "", Tags: "",
  };
}

/** Fill in any missing fields so older or partial entries never crash a screen. */
export function normalize(movie) {
  const result = { ...emptyMovie(), ...movie };
  for (const key of SCHEMA_KEYS) {
    if (key !== "Favorite" && result[key] === null) result[key] = "";
  }
  result.Favorite = result.Favorite === true;
  return result;
}

/** Clean up what was typed: trim, tidy numbers, keep the data format consistent. */
export function tidy(input) {
  const movie = normalize(input);

  for (const key of ["Title", "Genre", "Director", "Poster"]) {
    movie[key] = String(movie[key]).trim();
  }

  for (const key of ["Year", "IMDB", "Rotten Tomatoes", "Personal Rating", "Runtime", "season", "episode"]) {
    movie[key] = normalizeDigits(movie[key]).trim();
  }

  // "120" becomes "120 min", the same look as data from OMDb.
  if (/^\d+$/.test(movie.Runtime)) movie.Runtime += " min";

  // Ratings are stored like "8.0"; an empty personal rating is "0.0".
  const personal = Number(movie["Personal Rating"]);
  if (movie["Personal Rating"] !== "" && Number.isFinite(personal)) {
    movie["Personal Rating"] = personal.toFixed(1);
  }
  if (movie["Personal Rating"] === "") movie["Personal Rating"] = "0.0";

  movie.Tags = normalizeTags(movie.Tags);
  movie.Watched = normalizeDigits(movie.Watched).trim();

  // Season and episode belong to series only.
  if (movie.Movie_type !== "series") {
    movie.season = "";
    movie.episode = "";
  }

  return movie;
}

/**
 * What is wrong with a movie, or "" when it is fine.
 * `otherKeys` is the set of title keys already in the collection.
 */
export function check(movie, otherKeys) {
  const title = String(movie.Title ?? "").trim();

  if (!title) return t("Please enter a title.");

  if (otherKeys.has(titleKey(title))) {
    return t("'{title}' is already in your collection.", { title });
  }

  const year = String(movie.Year ?? "").trim();
  if (year && !/^\d{4}([-–]\d{0,4})?$/.test(year)) {
    return t("Year must be a 4-digit year, for example 2010.");
  }

  const watched = String(movie.Watched ?? "").trim();
  if (watched && !isRealDate(watched)) return t("Watched date must look like 2026-12-31.");

  for (const [key, label, high] of [
    ["IMDB", t("IMDb"), 10],
    ["Rotten Tomatoes", t("Rotten Tomatoes"), 100],
    ["Personal Rating", t("Personal rating"), 10],
  ]) {
    const value = String(movie[key] ?? "").trim();
    if (value && value !== "N/A") {
      const number = Number(value);
      if (!Number.isFinite(number)) return t("{label} must be a number.", { label });
      if (number < 0 || number > high) return t("{label} must be between 0 and {high}.", { label, high });
    }
  }

  if (movie.Movie_type === "series") {
    for (const [key, label] of [["season", t("Season")], ["episode", t("Episode")]]) {
      const value = String(movie[key] ?? "").trim();
      if (value && !/^\d+$/.test(value)) return t("{label} must be a whole number.", { label });
    }
  }

  return "";
}

export const FILTERS = [
  ["All", t("All")], ["movie", t("Movies")], ["series", t("Series")],
  ["Watching", t("Watching")], ["Dropped", t("Dropped")],
];

export const SORTS = [
  ["(A-Z)", t("A → Z")], ["(Z-A)", t("Z → A")], ["IMDB", t("IMDb rating")],
  ["Year", t("Year")], ["Runtime", t("Runtime")],
];

/** Apply the search box, the filter and the sort, in that order. */
export function view(movies, { query = "", filter = "All", sort = "(A-Z)", tag = "" } = {}) {
  const needle = query.trim().toLowerCase();
  let shown = movies.slice();

  if (needle) shown = shown.filter((m) => String(m.Title).toLowerCase().includes(needle));
  if (tag) shown = shown.filter((m) => tagList(m).some((one) => one.toLowerCase() === tag.toLowerCase()));

  if (filter === "movie" || filter === "series") {
    shown = shown.filter((m) => String(m.Movie_type).toLowerCase() === filter);
  } else if (filter === "Watching" || filter === "Dropped") {
    shown = shown.filter((m) => m.status === filter);
  }

  const byTitle = (m) => String(m.Title).toLowerCase();
  const compareText = (a, b) => (byTitle(a) < byTitle(b) ? -1 : byTitle(a) > byTitle(b) ? 1 : 0);

  if (sort === "(A-Z)") shown.sort(compareText);
  else if (sort === "(Z-A)") shown.sort((a, b) => compareText(b, a));
  else if (sort === "IMDB") shown.sort((a, b) => sortNumber(b.IMDB) - sortNumber(a.IMDB));
  else if (sort === "Year") shown.sort((a, b) => sortNumber(b.Year) - sortNumber(a.Year));
  else if (sort === "Runtime") shown.sort((a, b) => sortNumber(b.Runtime) - sortNumber(a.Runtime));

  return shown;
}

/** Counts and averages for the statistics screen. */
export function stats(movies) {
  const byStatus = Object.fromEntries(STATUSES.map((s) => [s, 0]));
  let imdbTotal = 0, imdbCount = 0, personalTotal = 0, personalCount = 0;
  const result = { total: movies.length, movie: 0, series: 0, other: 0, favorites: 0 };

  for (const m of movies) {
    if (m.Movie_type === "movie") result.movie += 1;
    else if (m.Movie_type === "series") result.series += 1;
    else result.other += 1;

    if (m.status in byStatus) byStatus[m.status] += 1;
    if (m.Favorite === true) result.favorites += 1;

    const imdb = parseFloat(m.IMDB);
    if (Number.isFinite(imdb)) { imdbTotal += imdb; imdbCount += 1; }

    const personal = parseFloat(m["Personal Rating"]);
    if (Number.isFinite(personal) && personal > 0) { personalTotal += personal; personalCount += 1; }
  }

  return {
    ...result,
    byStatus,
    avgImdb: imdbCount ? imdbTotal / imdbCount : null,
    avgPersonal: personalCount ? personalTotal / personalCount : null,
  };
}

/** Build a new entry from an OMDb answer, with the same fields the desktop app saves. */
export function movieFromOmdb(data) {
  const rotten = (data.Ratings || []).find((r) => r.Source === "Rotten Tomatoes");
  const year = String(data.Year ?? "").match(/\d{4}/);
  const clean = (value) => (value === "N/A" || value === undefined ? "" : String(value));

  return {
    ...emptyMovie(),
    Title: clean(data.Title),
    Movie_type: data.Type === "series" ? "series" : data.Type === "movie" ? "movie" : "Other",
    IMDB: clean(data.imdbRating),
    "Rotten Tomatoes": rotten ? String(rotten.Value).replace("%", "").trim() : "",
    Genre: clean(data.Genre),
    Year: year ? year[0] : "",
    Runtime: clean(data.Runtime),
    Director: clean(data.Director),
    Poster: clean(data.Poster),
  };
}

/** A movie for a "backup with posters" file: movies.json fields, plus the picture itself as PosterData. */
export function forBackup(movie) {
  const result = {};
  for (const key of SCHEMA_KEYS) result[key] = movie[key];
  if (String(result.Poster).startsWith("data:")) {
    result.PosterData = result.Poster;
    result.Poster = "";
  }
  return result;
}

/** A movie as it appears in movies.json (nothing extra). */
export function forExport(movie) {
  const result = {};
  for (const key of SCHEMA_KEYS) result[key] = movie[key];
  // A poster saved on the phone is an image, not a file name the PC could use.
  if (String(result.Poster).startsWith("data:")) result.Poster = "";
  return result;
}

/**
 * Read a movies.json file (the PC app's format, or this app's backup).
 * Returns {fresh, duplicates, invalid}: the movies that can be added, how many
 * are already in the library (or repeated in the file), and how many were unusable.
 * Poster file names from the PC mean nothing on a phone, so they are dropped;
 * web addresses and pictures are kept.
 */
export function parseImport(text, existingKeys) {
  let data;
  try {
    data = JSON.parse(String(text).replace(/^\uFEFF/, ""));
  } catch {
    return { error: t("That file is not a valid movies.json.") };
  }

  if (data && !Array.isArray(data) && Array.isArray(data.movies)) data = data.movies;
  if (!Array.isArray(data)) return { error: t("That file does not look like a movies.json list.") };

  const seen = new Set(existingKeys);
  const result = { fresh: [], duplicates: 0, invalid: 0 };

  for (const item of data) {
    if (!item || typeof item !== "object" || Array.isArray(item)) { result.invalid += 1; continue; }

    // PosterData is a picture embedded by "Backup with posters" or by the PC's export_for_phone.py
    const { PosterData, ...rest } = item;
    const movie = tidy(rest);
    const embedded = typeof PosterData === "string" && PosterData.length < 700_000 && /^data:image\/(jpeg|png|webp);base64,/i.test(PosterData);
    if (embedded) movie.Poster = PosterData;
    else if (!/^(https?:|data:image\/)/i.test(movie.Poster)) movie.Poster = "";
    if (!STATUSES.includes(movie.status)) movie.status = "Later";
    if (!["movie", "series", "Other"].includes(movie.Movie_type)) movie.Movie_type = "movie";

    const key = titleKey(movie.Title);
    if (key && seen.has(key)) { result.duplicates += 1; continue; }

    if (check(movie, new Set()) ) { result.invalid += 1; continue; }

    seen.add(key);
    result.fresh.push(movie);
  }

  return result;
}

// ---------------------------------------------------------------------------
// Tags ("lists") and the watched date
// ---------------------------------------------------------------------------

/** "weekend، Family ,family" -> "weekend, Family": split on commas (also the Persian one), trim, drop repeats. */
export function normalizeTags(text) {
  const seen = new Set();
  const tags = [];

  for (const raw of String(text ?? "").split(/[,\u060c;\n]+/)) {
    const tag = raw.replace(/\s+/g, " ").trim().slice(0, 24);
    if (tag && !seen.has(tag.toLowerCase())) {
      seen.add(tag.toLowerCase());
      tags.push(tag);
    }
  }

  return tags.slice(0, 12).join(", ");
}

/** A movie's tags as a list. */
export function tagList(movie) {
  return normalizeTags(movie.Tags).split(", ").filter(Boolean);
}

/** Every tag in the library with how many movies use it, most used first: [[tag, count]]. */
export function allTags(movies) {
  const counts = new Map();
  const names = new Map();

  for (const movie of movies) {
    for (const tag of tagList(movie)) {
      const key = tag.toLowerCase();
      counts.set(key, (counts.get(key) || 0) + 1);
      if (!names.has(key)) names.set(key, tag);
    }
  }

  return [...counts.entries()]
    .sort((a, b) => b[1] - a[1] || names.get(a[0]).localeCompare(names.get(b[0])))
    .map(([key, count]) => [names.get(key), count]);
}

/** True for a real calendar day written as 2026-12-31. */
export function isRealDate(text) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(text);
  if (!match) return false;
  const [, year, month, day] = match.map(Number);
  const date = new Date(Date.UTC(year, month - 1, day));
  return date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 && date.getUTCDate() === day;
}

// ---------------------------------------------------------------- year in review

const minutes = (movie) => Number(String(movie.Runtime).match(/\d+/)?.[0] || 0);
const score = (movie) => Number(movie["Personal Rating"]) || 0;

/** The years that have something to show, newest first. */
export function reviewYears(movies) {
  const years = movies.filter((m) => m.status === "Saw" && isRealDate(m.Watched || "")).map((m) => m.Watched.slice(0, 4));
  return [...new Set(years)].sort().reverse();
}

/** Everything the "Year in review" screen says about one year. */
export function review(movies, year) {
  const seen = movies.filter((m) => m.status === "Saw" && isRealDate(m.Watched || "") && m.Watched.startsWith(`${year}-`));

  const months = Array(12).fill(0);
  const genres = new Map();
  for (const movie of seen) {
    months[Number(movie.Watched.slice(5, 7)) - 1] += 1;
    for (const genre of String(movie.Genre).split(",").map((g) => g.trim()).filter((g) => g && g !== "N/A")) {
      genres.set(genre, (genres.get(genre) || 0) + 1);
    }
  }

  const rated = seen.filter((m) => score(m) > 0);
  const films = seen.filter((m) => m.Movie_type !== "series");

  return {
    total: seen.length,
    films: films.length,
    series: seen.length - films.length,
    hours: Math.round(films.reduce((sum, m) => sum + minutes(m), 0) / 60),   // a series' runtime is one episode
    average: rated.length ? rated.reduce((sum, m) => sum + score(m), 0) / rated.length : null,
    favorites: seen.filter((m) => m.Favorite).length,
    genres: [...genres].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).slice(0, 3),
    months,
    top: rated.slice().sort((a, b) => score(b) - score(a) || String(a.Title).localeCompare(String(b.Title))).slice(0, 3),
  };
}
