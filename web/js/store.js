// Everything is stored on this phone, in the browser's IndexedDB.
//
//   profiles  one record per profile: name and a salted password hash
//   movies    one record per movie, keyed by [profileId, titleKey]
//
// Each profile only ever reads and writes its own movies. Passwords are never
// stored, only a random salt and a PBKDF2-SHA256 hash. That keeps casual
// visitors out of a profile; it is not protection against someone who can read
// the phone's files.

import { normalize, titleKey } from "./movies.js";
import { OMDB_DEFAULT_KEY } from "./config.js";
import { t } from "./i18n.js";

const DB_NAME = "movie-tracker";
const DB_VERSION = 1;
const ITERATIONS = 150_000;

export const MIN_PASSWORD_LENGTH = 4;

export class StoreError extends Error {}

// ------------------------------------------------------------------ database

let dbPromise = null;

function openDb() {
  if (!dbPromise) {
    dbPromise = new Promise((resolve, reject) => {
      const request = indexedDB.open(DB_NAME, DB_VERSION);

      request.onupgradeneeded = () => {
        const db = request.result;
        db.createObjectStore("profiles", { keyPath: "id" });
        const movies = db.createObjectStore("movies", { keyPath: ["profileId", "key"] });
        movies.createIndex("byProfile", "profileId");
      };

      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
  }
  return dbPromise;
}

/** Run work(stores) inside one transaction; resolves when it has committed. */
async function transaction(storeNames, mode, work) {
  const db = await openDb();

  return new Promise((resolve, reject) => {
    const tx = db.transaction(storeNames, mode);
    const stores = Object.fromEntries(storeNames.map((name) => [name, tx.objectStore(name)]));
    let result;

    Promise.resolve(work(stores, tx))
      .then((value) => { result = value; })
      .catch((error) => { try { tx.abort(); } catch { /* already finished */ } reject(error); });

    tx.oncomplete = () => resolve(result);
    tx.onerror = () => reject(tx.error);
    tx.onabort = () => reject(tx.error || new StoreError(t("The change was cancelled.")));
  });
}

function wrap(request) {
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

/** Wipe all data. Used by the automated tests only. */
export async function _deleteEverything() {
  const db = await openDb();
  db.close();
  dbPromise = null;
  await new Promise((resolve, reject) => {
    const request = indexedDB.deleteDatabase(DB_NAME);
    request.onsuccess = resolve;
    request.onerror = () => reject(request.error);
    request.onblocked = resolve;
  });
}

// ------------------------------------------------------------------- passwords

const toHex = (bytes) => [...new Uint8Array(bytes)].map((b) => b.toString(16).padStart(2, "0")).join("");
const fromHex = (hex) => new Uint8Array(hex.match(/../g).map((byte) => parseInt(byte, 16)));

async function hashPassword(password, saltBytes, iterations = ITERATIONS) {
  if (!globalThis.crypto || !crypto.subtle) {
    throw new StoreError(t("Passwords need a secure page. Open the app from its https:// address."));
  }

  const key = await crypto.subtle.importKey(
    "raw", new TextEncoder().encode(password), "PBKDF2", false, ["deriveBits"]
  );
  const bits = await crypto.subtle.deriveBits(
    { name: "PBKDF2", hash: "SHA-256", salt: saltBytes, iterations }, key, 256
  );
  return toHex(bits);
}

function sameText(a, b) {
  if (a.length !== b.length) return false;
  let difference = 0;
  for (let i = 0; i < a.length; i++) difference |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return difference === 0;
}

export function validateName(name) {
  const trimmed = String(name ?? "").trim();
  if (trimmed.length < 2) return t("Name must be at least 2 characters.");
  if (trimmed.length > 24) return t("Name can be at most 24 characters.");
  if (!/^[\p{L}\p{N}_][\p{L}\p{N}_ \-]*$/u.test(trimmed)) {
    return t("Use letters, numbers, spaces, - and _ only.");
  }
  return "";
}

export function validatePassword(password) {
  const value = String(password ?? "");
  if (value.length < MIN_PASSWORD_LENGTH) return t("Password must be at least {n} characters.", { n: MIN_PASSWORD_LENGTH });
  if (value.length > 128) return t("Password can be at most 128 characters.");
  return "";
}

// -------------------------------------------------------------------- profiles

const publicProfile = (p) => ({ id: p.id, name: p.name, created: p.created, lastLogin: p.lastLogin || "" });

/** Profiles for the login screen, most recently used first. No password data. */
export async function listProfiles() {
  const db = await openDb();
  const all = await wrap(db.transaction("profiles").objectStore("profiles").getAll());

  return all
    .map(publicProfile)
    .sort((a, b) => a.name.localeCompare(b.name))
    .sort((a, b) => b.lastLogin.localeCompare(a.lastLogin));
}

export async function createProfile(name, password) {
  const problem = validateName(name) || validatePassword(password);
  if (problem) throw new StoreError(problem);

  const trimmed = name.trim();
  const existing = await listProfiles();

  if (existing.some((p) => p.name.toLowerCase() === trimmed.toLowerCase())) {
    throw new StoreError(t("A profile named '{name}' already exists.", { name: trimmed }));
  }

  const salt = crypto.getRandomValues(new Uint8Array(16));
  const record = {
    id: crypto.randomUUID(),
    name: trimmed,
    salt: toHex(salt),
    iterations: ITERATIONS,
    hash: await hashPassword(password, salt),
    created: new Date().toISOString(),
    lastLogin: "",
  };

  await transaction(["profiles"], "readwrite", ({ profiles }) => wrap(profiles.add(record)));
  return publicProfile(record);
}

async function getRecord(id) {
  const db = await openDb();
  return wrap(db.transaction("profiles").objectStore("profiles").get(id));
}

async function passwordMatches(record, password) {
  const hash = await hashPassword(password ?? "", fromHex(record.salt), record.iterations);
  return sameText(hash, record.hash);
}

/** Check a login. Returns the profile on success, otherwise null. */
export async function authenticate(id, password) {
  const record = await getRecord(id);
  if (!record) return null;
  if (!(await passwordMatches(record, password))) return null;

  record.lastLogin = new Date().toISOString();
  await transaction(["profiles"], "readwrite", ({ profiles }) => wrap(profiles.put(record)));
  return publicProfile(record);
}

export async function changePassword(id, oldPassword, newPassword) {
  const record = await getRecord(id);

  if (!record || !(await passwordMatches(record, oldPassword))) {
    throw new StoreError(t("The current password is wrong."));
  }

  const problem = validatePassword(newPassword);
  if (problem) throw new StoreError(problem);

  const salt = crypto.getRandomValues(new Uint8Array(16));
  record.salt = toHex(salt);
  record.iterations = ITERATIONS;
  record.hash = await hashPassword(newPassword, salt);

  await transaction(["profiles"], "readwrite", ({ profiles }) => wrap(profiles.put(record)));
}

/** Delete a profile and all of its movies. The password must be right. */
export async function deleteProfile(id, password) {
  const record = await getRecord(id);

  if (!record || !(await passwordMatches(record, password))) {
    throw new StoreError(t("That password is not right."));
  }

  await transaction(["profiles", "movies"], "readwrite", async ({ profiles, movies }) => {
    const keys = await wrap(movies.index("byProfile").getAllKeys(id));
    await Promise.all(keys.map((key) => wrap(movies.delete(key))));
    await wrap(profiles.delete(id));
  });
}

// ---------------------------------------------------------------------- movies

/** All of a profile's movies. */
export async function loadMovies(profileId) {
  const db = await openDb();
  const records = await wrap(
    db.transaction("movies").objectStore("movies").index("byProfile").getAll(profileId)
  );
  return records.map((record) => normalize(record.movie));
}

/**
 * Save a movie. When `previousTitle` is given the movie is being edited, and its
 * old record is removed if the title changed. Refuses a title that is already used.
 */
export async function saveMovie(profileId, movie, previousTitle = null) {
  const key = titleKey(movie.Title);
  const oldKey = previousTitle === null ? null : titleKey(previousTitle);

  await transaction(["movies"], "readwrite", async ({ movies }) => {
    if (key !== oldKey) {
      const clash = await wrap(movies.get([profileId, key]));
      if (clash) throw new StoreError(`'${movie.Title.trim()}' is already in your collection.`);
    }

    if (oldKey !== null && oldKey !== key) await wrap(movies.delete([profileId, oldKey]));

    await wrap(movies.put({ profileId, key, movie }));
  });
}

/** Replace every movie of a profile with this list (used when the cloud copy is downloaded). */
export async function replaceMovies(profileId, list) {
  await transaction(["movies"], "readwrite", async ({ movies }) => {
    const keys = await wrap(movies.index("byProfile").getAllKeys(profileId));
    await Promise.all(keys.map((key) => wrap(movies.delete(key))));
    for (const movie of list) await wrap(movies.put({ profileId, key: titleKey(movie.Title), movie }));
  });
}

/** Remove a profile's movies from this device only. */
export async function clearMovies(profileId) {
  await replaceMovies(profileId, []);
}

export async function deleteMovie(profileId, title) {
  await transaction(["movies"], "readwrite", ({ movies }) => wrap(movies.delete([profileId, titleKey(title)])));
}

// -------------------------------------------------------------------- settings

export const settings = {
  /** The key to use: the person's own if they saved one, otherwise the one built into the app. */
  get omdbKey() { return localStorage.getItem("omdbKey") || OMDB_DEFAULT_KEY; },
  /** Only a key the person saved themselves ("" when they rely on the built-in one). */
  get ownKey() { return localStorage.getItem("omdbKey") || ""; },
  set omdbKey(value) { String(value).trim() ? localStorage.setItem("omdbKey", String(value).trim()) : localStorage.removeItem("omdbKey"); },
};

/** Stay logged in until the app is closed (sessionStorage is cleared then). */
export const session = {
  get profileId() { return sessionStorage.getItem("profileId") || ""; },
  set profileId(value) { value ? sessionStorage.setItem("profileId", value) : sessionStorage.removeItem("profileId"); },
};
