// Talks to Supabase (accounts and the movies table) with plain fetch calls.
// No library is needed. Everything here fails with a CloudError whose message
// is safe to show to the person using the app.
import { CLOUD } from "./config.js";
import { t } from "./i18n.js";

export const enabled = Boolean(CLOUD.url && CLOUD.anonKey);

export class CloudError extends Error {
  constructor(message, { offline = false, status = 0 } = {}) {
    super(message);
    this.offline = offline;
    this.status = status;
  }
}

export const MIN_PASSWORD_LENGTH = 6;   // Supabase's default minimum
const AUTH_KEY = "mt.cloud.auth";
const TIMEOUT_MS = 12_000;

let auth = readAuth();

function readAuth() {
  try { return JSON.parse(localStorage.getItem(AUTH_KEY)) || null; } catch { return null; }
}

function writeAuth(value) {
  auth = value;
  if (value) localStorage.setItem(AUTH_KEY, JSON.stringify(value));
  else localStorage.removeItem(AUTH_KEY);
}

export const hasSession = () => Boolean(auth && auth.refresh_token);

/** The signed-in person: {id, email, created}, or null. */
export function currentUser() {
  return auth && auth.user ? { id: auth.user.id, email: auth.user.email, created: auth.user.created_at || "" } : null;
}

// ------------------------------------------------------------------- plumbing

function friendly(status, body) {
  const raw = String(body?.error_description || body?.msg || body?.message || body?.error || "").trim();
  const text = raw.toLowerCase();

  if (/invalid login credentials/.test(text)) return t("Wrong email or password.");
  if (/already registered|already been registered/.test(text)) return t("An account with this email already exists. Try signing in.");
  if (/email not confirmed/.test(text)) return t("Please confirm your email first (check your inbox), then sign in.");
  if (/password should be at least|weak password/.test(text)) return t("Password must be at least {n} characters.", { n: MIN_PASSWORD_LENGTH });
  if (/valid email|invalid.*email|unable to validate email/.test(text)) return t("That email address does not look right.");
  if (/rate limit|too many/.test(text) || status === 429) return t("Too many attempts. Please wait a minute and try again.");
  if (/signups? (not allowed|are disabled)|signup is disabled/.test(text)) return t("New accounts are turned off for this app.");
  if (status === 401 || status === 403) return t("Your session expired. Please sign in again.");
  return raw || t("Something went wrong. Please try again.");
}

// Old-style keys ("eyJ...") are JWTs and are also sent as the bearer token. The newer
// "sb_publishable_..." keys are not JWTs: they go in the apikey header only.
const anonIsJwt = CLOUD.anonKey.startsWith("eyJ");

async function request(path, { method = "GET", body, token = anonIsJwt ? CLOUD.anonKey : "", headers = {} } = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);

  let response;
  try {
    response = await fetch(CLOUD.url.replace(/\/+$/, "") + path, {
      method,
      signal: controller.signal,
      headers: {
        apikey: CLOUD.anonKey,
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
        ...headers,
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new CloudError(t("Could not reach the server. Check your internet connection."), { offline: true });
  } finally {
    clearTimeout(timer);
  }

  const text = await response.text();
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch { /* not JSON */ }

  if (!response.ok) throw new CloudError(friendly(response.status, data), { status: response.status });
  return data;
}

function remember(session, fallbackUser) {
  writeAuth({
    access_token: session.access_token,
    refresh_token: session.refresh_token,
    expires_at: session.expires_at || Math.floor(Date.now() / 1000) + (session.expires_in || 3600),
    user: session.user || fallbackUser || auth?.user,
  });
  return currentUser();
}

/** A valid access token, refreshing it first when it is about to expire. */
async function accessToken() {
  if (!auth) throw new CloudError(t("Please sign in."), { status: 401 });

  if (auth.expires_at - 30 > Date.now() / 1000) return auth.access_token;

  try {
    const session = await request("/auth/v1/token?grant_type=refresh_token", { method: "POST", body: { refresh_token: auth.refresh_token } });
    remember(session);
    return auth.access_token;
  } catch (error) {
    if (!error.offline) writeAuth(null);   // the refresh token was refused: signed out
    throw error;
  }
}

async function authed(path, options = {}) {
  return request(path, { ...options, token: await accessToken() });
}

// -------------------------------------------------------------------- accounts

const cleanEmail = (email) => String(email ?? "").trim().toLowerCase();

export function validateCredentials(email, password) {
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(cleanEmail(email))) return t("That email address does not look right.");
  if (String(password ?? "").length < MIN_PASSWORD_LENGTH) return t("Password must be at least {n} characters.", { n: MIN_PASSWORD_LENGTH });
  if (String(password).length > 72) return t("Password can be at most 72 characters.");
  return "";
}

/** Create an account. Returns {user} when signed in, or {needsConfirmation: true}. */
export async function signUp(email, password) {
  const problem = validateCredentials(email, password);
  if (problem) throw new CloudError(problem);

  const data = await request("/auth/v1/signup", { method: "POST", body: { email: cleanEmail(email), password } });

  if (data && data.access_token) return { user: remember(data) };
  return { needsConfirmation: true };
}

export async function signIn(email, password) {
  if (!cleanEmail(email) || !password) throw new CloudError(t("Enter your email and password."));

  const data = await request("/auth/v1/token?grant_type=password", { method: "POST", body: { email: cleanEmail(email), password } });
  return remember(data);
}

/** Use the saved login from an earlier visit. Resolves to the user, or null when signed out. */
export async function restore() {
  if (!hasSession()) return null;
  await accessToken();           // may throw when offline; the caller can fall back to the saved copy
  return currentUser();
}

export async function signOut() {
  const token = auth && auth.access_token;
  writeAuth(null);
  if (token) {
    try { await request("/auth/v1/logout", { method: "POST", token }); } catch { /* the device is signed out either way */ }
  }
}

export async function changePassword(newPassword) {
  const problem = validateCredentials(currentUser()?.email || "a@b.co", newPassword);
  if (problem) throw new CloudError(problem);
  await authed("/auth/v1/user", { method: "PUT", body: { password: newPassword } });
}

// ----------------------------------------------------------------------- movies

/** Every movie this person has in the cloud: [{key, movie}]. */
export async function fetchMovies() {
  const rows = [];
  const page = 500;

  for (let from = 0; ; from += page) {
    const batch = await authed(`/rest/v1/movies?select=title_key,movie&order=title_key.asc&limit=${page}&offset=${from}`);
    rows.push(...batch.map((row) => ({ key: row.title_key, movie: row.movie })));
    if (batch.length < page) return rows;
  }
}

export async function putMovie(key, movie) {
  const user = currentUser();
  await authed("/rest/v1/movies?on_conflict=user_id,title_key", {
    method: "POST",
    headers: { Prefer: "resolution=merge-duplicates,return=minimal" },
    body: { user_id: user.id, title_key: key, movie, updated_at: new Date().toISOString() },
  });
}

export async function deleteMovie(key) {
  await authed(`/rest/v1/movies?title_key=eq.${encodeURIComponent(key)}`, { method: "DELETE", headers: { Prefer: "return=minimal" } });
}

export async function deleteAllMovies() {
  await authed(`/rest/v1/movies?user_id=eq.${encodeURIComponent(currentUser().id)}`, { method: "DELETE", headers: { Prefer: "return=minimal" } });
}
