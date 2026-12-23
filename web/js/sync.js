// Keeps this device and the cloud in step.
//
// Every change is saved on the device first (so the app is instant and works
// offline), then put in a small queue that is sent to the cloud. If the phone is
// offline the queue simply waits and is sent later. Signing in downloads the
// cloud copy, which is the source of truth between devices.
import * as cloud from "./cloud.js";
import * as store from "./store.js";
import { normalize, titleKey } from "./movies.js";

const QUEUE_KEY = "mt.cloud.queue";
const STAMP_KEY = "mt.cloud.synced";

export const syncStatus = { error: "" };

const readQueue = () => { try { return JSON.parse(localStorage.getItem(QUEUE_KEY)) || []; } catch { return []; } };
const writeQueue = (queue) => localStorage.setItem(QUEUE_KEY, JSON.stringify(queue));

export const pendingCount = (userId) => readQueue().filter((op) => op.userId === userId).length;
export const lastSynced = () => localStorage.getItem(STAMP_KEY) || "";

/** Remember a change to send. One entry per movie: a newer change replaces an older one. */
export function record(userId, { put, remove }) {
  const queue = readQueue();
  const add = (op) => {
    const index = queue.findIndex((entry) => entry.userId === userId && entry.key === op.key);
    if (index >= 0) queue.splice(index, 1);
    queue.push({ userId, ...op });
  };

  if (remove) add({ type: "del", key: titleKey(remove) });
  if (put) add({ type: "put", key: titleKey(put.Title), movie: put });

  writeQueue(queue);
}

let flushing = null;

async function sendQueue(userId) {
  for (;;) {
    const next = readQueue().find((op) => op.userId === userId);
    if (!next) return true;

    try {
      if (next.type === "put") await cloud.putMovie(next.key, next.movie);
      else await cloud.deleteMovie(next.key);
    } catch (error) {
      if (error.offline) return false;                       // try again later
      syncStatus.error = error.message;
      if (error.status === 401 || error.status === 403) return false;
      // a change the server refuses would block the queue forever: drop it
    }

    const queue = readQueue();
    const index = queue.findIndex((op) => op.userId === userId && op.key === next.key && op.type === next.type);
    if (index >= 0) queue.splice(index, 1);
    writeQueue(queue);
  }
}

/** Send waiting changes. Resolves true when nothing is left waiting for this person. */
export function flush(userId) {
  // Calls made while a send is running wait for it, then check the queue again,
  // so a change made mid-send is never left behind.
  if (flushing) {
    return flushing.then(() => flush(userId));
  }

  const run = sendQueue(userId);
  flushing = run;
  const release = () => { if (flushing === run) flushing = null; };
  run.then(release, release);
  return run;
}

/**
 * Download the cloud copy into this device. Skipped (returns false) while changes
 * are still waiting to be sent, so nothing typed offline is ever overwritten.
 * Returns true when the device now matches the cloud.
 */
export async function pull(userId) {
  if (!(await flush(userId))) return false;

  const rows = await cloud.fetchMovies();
  await store.replaceMovies(userId, rows.map((row) => normalize(row.movie)));
  syncStatus.error = "";
  localStorage.setItem(STAMP_KEY, new Date().toISOString());
  return true;
}

/** Push then pull, never throwing. Resolves true when the device now matches the cloud. */
export async function syncNow(userId) {
  try {
    return await pull(userId);
  } catch (error) {
    if (!error.offline) syncStatus.error = error.message;
    return false;
  }
}
