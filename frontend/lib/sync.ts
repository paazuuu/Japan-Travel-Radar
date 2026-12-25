// Keeps favourites and saved plans in step with the signed-in account.
//
// The browser copy is what the UI reads, so everything works signed out and
// offline. Each change is also queued; syncing sends the queue, then replaces
// the browser copy with the account's. Sending first means a change made offline
// is not lost, and replacing (not merging) means a removal on another device
// does not come back.
"use client";

import { browserBase } from "./api";
import {
  clearAccountData, clearToken, getPending, getToken, joinAccount, replaceFavorites,
  replacePlans, setPending, setToken, type PendingChange,
} from "./store";

const MINE = () => `${browserBase()}/api/v1/me`;

function call(path: string, method = "GET"): Promise<Response> {
  return fetch(`${MINE()}/${path}`, {
    method, cache: "no-store", headers: { Authorization: `Bearer ${getToken()}` },
  });
}

async function run(): Promise<boolean> {
  if (!getToken()) return false;
  joinAccount();
  try {
    for (const change of getPending()) {
      const res = await call(`${change.kind}/${change.id}`, change.on ? "PUT" : "DELETE");
      if (res.status === 401) {
        clearToken();
        return false;
      }
      // 404/422: the spot or plan no longer exists, so there is nothing to retry.
      if (!res.ok && res.status !== 404 && res.status !== 422) return false;
      setPending(getPending().filter((c) => !same(c, change)));
    }
    const [favorites, plans] = await Promise.all([call("favorites"), call("plans")]);
    if (favorites.status === 401) clearToken();
    if (!favorites.ok || !plans.ok) return false;
    const [spots, saved] = [await favorites.json(), await plans.json()];
    // A change made while these were loading is still queued: keep the browser
    // copy and let the sync that change started bring both sides together.
    if (getPending().length > 0) return false;
    replaceFavorites(spots.map((s: { id: string; name: string }) => ({ id: s.id, name: s.name })));
    replacePlans(
      saved.map((p: { id: string; origin: string; summary?: string | null; saved_at: string }) => ({
        id: p.id, origin: p.origin, summary: p.summary ?? undefined, at: Date.parse(p.saved_at),
      }))
    );
    return true;
  } catch {
    return false; // offline: the queue is kept for next time
  }
}

const same = (a: PendingChange, b: PendingChange) =>
  a.kind === b.kind && a.id === b.id && a.on === b.on;

// One sync at a time, in order, so two never send the same queue entry.
let queue: Promise<boolean> = Promise.resolve(true);
export function sync(): Promise<boolean> {
  queue = queue.then(run);
  return queue;
}

/** Signs in and adds what this browser already had to the account. */
export function signIn(token: string): Promise<boolean> {
  setToken(token);
  return sync();
}

/**
 * Signs out and removes the account's data from this browser, so that the next
 * person to sign in here does not get it added to theirs. Returns false, leaving
 * everything as is, when some changes could not be sent and `force` is not set.
 */
export async function signOut(force = false): Promise<boolean> {
  await sync();
  if (getPending().length > 0 && getToken() && !force) return false;
  clearAccountData();
  clearToken();
  return true;
}
