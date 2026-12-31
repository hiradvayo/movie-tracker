// Looking a movie up on OMDb, and saving its poster on the phone.

import { t } from "./i18n.js";

const TIMEOUT_MS = 10_000;

async function fetchWithTimeout(url, options = {}, timeout = TIMEOUT_MS) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeout);
  try {
    return await fetch(url, { ...options, signal: controller.signal });
  } finally {
    clearTimeout(timer);
  }
}

/**
 * Look a title up. Always resolves to {status, data?}:
 *   ok        data is the OMDb answer
 *   nokey     no API key has been saved yet
 *   badkey    OMDb refused the key
 *   notfound  no movie with that title
 *   offline   no internet connection
 *   timeout   OMDb did not answer in time
 *   error     anything else
 */
export async function lookup(title, apiKey) {
  const name = String(title ?? "").trim();

  if (!name) return { status: "notfound" };
  if (!apiKey) return { status: "nokey" };

  const url = `https://www.omdbapi.com/?apikey=${encodeURIComponent(apiKey)}&t=${encodeURIComponent(name)}`;

  try {
    const response = await fetchWithTimeout(url);
    const data = await response.json().catch(() => null);

    if (!data) return { status: "error" };

    if (data.Response === "False") {
      return /api key/i.test(data.Error || "") ? { status: "badkey" } : { status: "notfound" };
    }

    return { status: "ok", data };
  } catch (error) {
    if (error && error.name === "AbortError") return { status: "timeout" };
    if (navigator.onLine === false) return { status: "offline" };
    return { status: "offline" };
  }
}

export const LOOKUP_MESSAGES = {
  nokey: t("Add your OMDb key first (Profile → OMDb key). It is free at omdbapi.com."),
  badkey: t("OMDb did not accept that key. Check it on the Profile screen."),
  notfound: t("No movie was found with that title. Please check the spelling and try again."),
  offline: t("Please check your internet connection."),
  timeout: t("The server didn't respond."),
  toomany: t("Too many matches. Type more of the title."),
  error: t("Something went wrong."),
};

/** Shrink an image file or blob to at most `maxSide` pixels and return a JPEG data URL. */
export async function imageToDataUrl(blob, maxSide = 420) {
  const bitmap = await createImageBitmap(blob);
  const scale = Math.min(1, maxSide / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(bitmap.width * scale));
  canvas.height = Math.max(1, Math.round(bitmap.height * scale));
  canvas.getContext("2d").drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  bitmap.close?.();
  return canvas.toDataURL("image/jpeg", 0.82);
}

/**
 * Download a poster and keep it on the phone as a small image, so it still
 * shows offline. Returns "" when the download fails.
 */
export async function downloadPoster(url) {
  if (!url || url === "N/A") return "";

  try {
    const response = await fetchWithTimeout(url, {}, 12_000);
    if (!response.ok) return "";
    return await imageToDataUrl(await response.blob());
  } catch {
    return "";
  }
}

// ---------------------------------------------------------------------------
// Searching. Many movies share one title, so a search lists every match and the
// person chooses. Every call resolves to {status, ...} like lookup() above.
// ---------------------------------------------------------------------------

/**
 * Best-known matches first: exact title, then titles with a poster (a good sign
 * that a title is well known), then the rest. OMDb's order is kept inside each group.
 */
export function rankResults(query, results) {
  const wanted = String(query ?? "").trim().toLowerCase();
  const rank = (item) => [
    String(item.Title ?? "").trim().toLowerCase() === wanted ? 0 : 1,
    item.Poster && item.Poster !== "N/A" ? 0 : 1,
  ];

  return results
    .map((item, index) => ({ item, index, key: rank(item) }))
    .sort((a, b) => a.key[0] - b.key[0] || a.key[1] - b.key[1] || a.index - b.index)
    .map((entry) => entry.item);
}

async function callOmdb(query, apiKey) {
  if (!apiKey) return { status: "nokey" };

  const url = `https://www.omdbapi.com/?apikey=${encodeURIComponent(apiKey)}&${query}`;

  try {
    const response = await fetchWithTimeout(url);
    const data = await response.json().catch(() => null);

    if (!data) return { status: "error" };

    if (data.Response === "False") {
      const reason = String(data.Error || "");
      if (/api key/i.test(reason)) return { status: "badkey" };
      if (/too many/i.test(reason)) return { status: "toomany" };
      return { status: "notfound" };
    }

    return { status: "ok", data };
  } catch (error) {
    if (error && error.name === "AbortError") return { status: "timeout" };
    return { status: "offline" };
  }
}

/** Every match for a title: {status: "ok", results, total}, ranked best-known first. */
export async function searchTitles(title, apiKey, page = 1) {
  const name = String(title ?? "").trim();
  if (!name) return { status: "notfound" };

  let answer = await callOmdb(`s=${encodeURIComponent(name)}&page=${page}`, apiKey);
  let wanted = name;
  let year = "";

  // "the body 2026": a year typed after the name narrows the search. The whole text is
  // tried first, so titles such as "Blade Runner 2049" still work.
  const typed = name.match(/^(.*\S)\s+\(?((?:19|20)\d\d)\)?$/);
  if (typed && answer.status === "notfound") {
    [, wanted, year] = typed;
    answer = await callOmdb(`s=${encodeURIComponent(wanted)}&y=${year}&page=${page}`, apiKey);
  }
  if (answer.status !== "ok") return answer;

  const list = Array.isArray(answer.data.Search) ? answer.data.Search : [];
  if (!list.length) return { status: "notfound" };

  const total = parseInt(answer.data.totalResults, 10);
  const count = Number.isFinite(total) ? total : list.length;
  const all = page === 1 && !year && count > list.length ? [...list, ...await recentNamesakes(wanted, list, apiKey)] : list;
  return { status: "ok", results: rankResults(wanted, all), total: count };
}

/**
 * New titles with exactly this name. A common name has hundreds of matches and OMDb sends
 * ten at a time, in its own order, so a film from this year can be dozens of pages down.
 */
async function recentNamesakes(name, found, apiKey) {
  const now = new Date().getFullYear();
  const answers = await Promise.all([now + 1, now, now - 1]
    .map((year) => callOmdb(`s=${encodeURIComponent(name)}&y=${year}`, apiKey)));

  const seen = new Set(found.map((item) => item.imdbID));
  return answers
    .flatMap((answer) => (answer.status === "ok" && Array.isArray(answer.data.Search) ? answer.data.Search : []))
    .filter((item) => {
      const same = String(item.Title ?? "").trim().toLowerCase() === name.toLowerCase() && !seen.has(item.imdbID);
      if (same) seen.add(item.imdbID);
      return same;
    });
}

/** The full details of one match, found by its IMDb id. */
export async function lookupById(imdbID, apiKey) {
  const id = String(imdbID ?? "").trim();
  if (!id) return { status: "notfound" };
  return callOmdb(`i=${encodeURIComponent(id)}`, apiKey);
}

/**
 * The poster web address for a title that is already in the library.
 * "Alien (1979)" is looked up as the title "Alien" and the year 1979, which is how
 * titles are renamed when two movies share a name.
 * Resolves to {status: "ok", url}, {status: "nopicture"}, or the same statuses as lookup().
 */
export async function findPosterUrl(title, year, apiKey) {
  let name = String(title ?? "").trim();
  let when = String(year ?? "").trim().slice(0, 4);

  const suffix = name.match(/^(.*\S)\s*\((\d{4})\)$/);
  if (suffix) { name = suffix[1]; when = suffix[2]; }

  if (!name) return { status: "notfound" };

  const answer = await callOmdb(`t=${encodeURIComponent(name)}` + (/^\d{4}$/.test(when) ? `&y=${when}` : ""), apiKey);
  if (answer.status !== "ok") return answer;

  const url = String(answer.data.Poster || "");
  return url && url !== "N/A" ? { status: "ok", url } : { status: "nopicture" };
}
