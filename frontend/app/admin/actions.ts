"use server";

import { revalidateTag } from "next/cache";
import { headers } from "next/headers";
import { adminSend, type SaveResult } from "../../lib/admin";
import { isAdmin } from "../../lib/adminAuth";
import { PUBLIC_TAG } from "../../lib/api";

// An action can be called from any address, not only /admin, so the middleware
// does not protect it. Each one goes through here. (Next.js itself refuses calls
// coming from another site.)
async function send(method: "PATCH" | "POST", path: string, body?: unknown): Promise<SaveResult> {
  if (!isAdmin((await headers()).get("authorization"))) return { ok: false, message: "ログインが必要です。" };
  const result = await adminSend(method, path, body);
  if (result.ok) revalidateTag(PUBLIC_TAG); // show the change on the site at once
  return result;
}

type Kind = "spots" | "events";
// Arguments come from the browser and end up in a path.
const safe = (value: string) => encodeURIComponent(String(value));
const kindOf = (kind: Kind) => (kind === "events" ? "events" : "spots");

export async function save(kind: Kind, id: string, changes: Record<string, unknown>) {
  return send("PATCH", `admin/${kindOf(kind)}/${safe(id)}`, changes);
}

export async function unlock(kind: Kind, id: string) {
  return send("POST", `admin/${kindOf(kind)}/${safe(id)}/unlock`);
}

export async function reviewDraft(spotId: string, platform: string, approve: boolean) {
  return send("POST", `content/drafts/${safe(spotId)}/${safe(platform)}/review`, { approve: approve === true });
}

export async function pageSeen(url: string) {
  return send("POST", "admin/pages/seen", { url: String(url) });
}

export async function collectNow() {
  return send("POST", "admin/collect");
}
