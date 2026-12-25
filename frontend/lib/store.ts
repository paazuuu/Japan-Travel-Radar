// Client-side persistence for PWA features (favorites, recently viewed, saved plans).
"use client";

const TOKEN = "jtr:token";
const FAV = "jtr:favorites";
const RECENT = "jtr:recent";
const PLANS = "jtr:plans";
const PENDING = "jtr:pending";
const JOINED = "jtr:joined";
const MAX_RECENT = 20;

/** Fired whenever saved data changes, so open components can re-read it. */
export const CHANGED = "jtr:changed";
/** Fired when a change needs sending to the signed-in account. */
export const NEEDS_SYNC = "jtr:needs-sync";

export interface SavedSpot { id: string; name: string; }
/** A change not yet sent to the account. */
export interface PendingChange { kind: "favorites" | "plans"; id: string; on: boolean; }
export interface SavedPlan { id: string; origin: string; summary?: string; at: number; }

function read<T>(key: string, fallback: T): T {
  if (typeof window === "undefined") return fallback;
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}
function write<T>(key: string, value: T) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* quota / private mode */
  }
  if (key === FAV || key === PLANS) window.dispatchEvent(new Event(CHANGED));
}

// ---- changes waiting to be sent to the account ----
export const getPending = () => read<PendingChange[]>(PENDING, []);
export const setPending = (list: PendingChange[]) => write(PENDING, list);
function enqueue(change: PendingChange) {
  if (!getToken()) return; // signing in later sends everything anyway
  const others = getPending().filter((c) => c.kind !== change.kind || c.id !== change.id);
  setPending([...others, change]);
  window.dispatchEvent(new Event(NEEDS_SYNC));
}
/**
 * The first sync after signing in queues everything this browser already has, so
 * it is added to the account instead of being replaced by it. Also covers people
 * who signed in before syncing existed.
 */
export function joinAccount() {
  if (read(JOINED, false)) return;
  setPending([
    ...getFavorites().map((s): PendingChange => ({ kind: "favorites", id: s.id, on: true })),
    ...getPlans().map((p): PendingChange => ({ kind: "plans", id: p.id, on: true })),
  ]);
  write(JOINED, true);
}
export const replaceFavorites = (list: SavedSpot[]) => write(FAV, list);
export const replacePlans = (list: SavedPlan[]) => write(PLANS, list);
export function clearAccountData() {
  write(PENDING, []);
  write(JOINED, false);
  write(FAV, []);
  write(PLANS, []);
  write(RECENT, []);
}

// ---- auth token (JWT) ----
export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return localStorage.getItem(TOKEN);
  } catch {
    return null;
  }
}
export function setToken(token: string) {
  write(JOINED, false);
  try {
    localStorage.setItem(TOKEN, token);
  } catch {
    /* ignore */
  }
}
export function clearToken() {
  try {
    localStorage.removeItem(TOKEN);
  } catch {
    /* ignore */
  }
}

// ---- favorites ----
export const getFavorites = () => read<SavedSpot[]>(FAV, []);
export const isFavorite = (id: string) => getFavorites().some((s) => s.id === id);
export function toggleFavorite(spot: SavedSpot): boolean {
  const list = getFavorites();
  const exists = list.some((s) => s.id === spot.id);
  const next = exists ? list.filter((s) => s.id !== spot.id) : [spot, ...list];
  write(FAV, next);
  enqueue({ kind: "favorites", id: spot.id, on: !exists });
  return !exists;
}

// ---- recently viewed ----
export const getRecent = () => read<SavedSpot[]>(RECENT, []);
export function pushRecent(spot: SavedSpot) {
  const list = getRecent().filter((s) => s.id !== spot.id);
  write(RECENT, [spot, ...list].slice(0, MAX_RECENT));
}

// ---- saved plans ----
export const getPlans = () => read<SavedPlan[]>(PLANS, []);
export function savePlan(plan: SavedPlan) {
  const list = getPlans().filter((p) => p.id !== plan.id);
  write(PLANS, [plan, ...list].slice(0, 100));
  enqueue({ kind: "plans", id: plan.id, on: true });
}
export function removePlan(id: string) {
  write(PLANS, getPlans().filter((p) => p.id !== id));
  enqueue({ kind: "plans", id, on: false });
}
