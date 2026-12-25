// Server-side only: talks to the admin API with the server's key.
import "server-only";
import { headers } from "next/headers";
import { notFound } from "next/navigation";
import { api, serverBase } from "./api";
import { isAdmin } from "./adminAuth";

/** Every admin page calls this first; the middleware is only the login prompt. */
export async function requireAdmin(): Promise<void> {
  if (!isAdmin((await headers()).get("authorization"))) notFound();
}

export interface Page<T> { total: number; items: T[]; }
export const PAGE_SIZE = 50;

/** One page of an admin list, from the query string of the page showing it. */
export async function adminPage<T>(path: string, sp: Record<string, string | string[] | undefined>, keys: string[]) {
  const page = Math.max(1, Math.floor(Number(sp.page)) || 1);
  const query = new URLSearchParams({ limit: String(PAGE_SIZE), offset: String((page - 1) * PAGE_SIZE) });
  const values: Record<string, string> = {};
  for (const key of keys) {
    const value = sp[key];
    if (typeof value === "string" && value) {
      values[key] = value;
      query.set(key, value);
    }
  }
  return { page, values, data: await api.admin<Page<T>>(`${path}?${query}`) };
}

export type SaveResult = { ok: true } | { ok: false; message: string };

export async function adminSend(method: "PATCH" | "POST", path: string, body?: unknown): Promise<SaveResult> {
  try {
    const res = await fetch(`${serverBase()}/api/v1/${path}`, {
      method,
      cache: "no-store",
      headers: { "Content-Type": "application/json", "X-Admin-Key": process.env.ADMIN_API_KEY ?? "" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    if (res.ok) return { ok: true };
    if (res.status === 404) return { ok: false, message: "見つかりません。削除された可能性があります。" };
    if (res.status === 422) return { ok: false, message: `入力内容を確認してください: ${problems(await res.json())}` };
    return { ok: false, message: `保存できませんでした（HTTP ${res.status}）` };
  } catch {
    return { ok: false, message: "サーバーに接続できませんでした。" };
  }
}

function problems(body: { detail?: string | { loc: (string | number)[]; msg: string }[] }): string {
  if (typeof body.detail === "string") return body.detail;
  return (body.detail ?? []).map((d) => `${d.loc.slice(1).join(".")} — ${d.msg}`).join(" / ");
}
