"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { collectNow, pageSeen } from "../../app/admin/actions";
import type { SaveResult } from "../../lib/admin";

function useAction(act: () => Promise<SaveResult>) {
  const router = useRouter();
  const [busy, startTransition] = useTransition();
  const [error, setError] = useState<string | null>(null);
  const run = () => startTransition(async () => {
    const result = await act();
    setError(result.ok ? null : result.message);
    if (result.ok) router.refresh();
  });
  return { busy, error, run };
}

export function SeenButton({ url, name }: { url: string; name: string }) {
  const { busy, error, run } = useAction(() => pageSeen(url));
  return (
    <>
      <button className="fav" disabled={busy} onClick={run} aria-label={`${name}を確認した`}>確認した</button>
      {error && <span role="alert" className="alert">{error}</span>}
    </>
  );
}

export function CollectButton({ running }: { running: boolean }) {
  const { busy, error, run } = useAction(collectNow);
  return (
    <p className="tagrow">
      <button className="primary" disabled={busy || running} onClick={run}>{running ? "更新しています" : "全部を今すぐ更新"}</button>
      {error && <span role="alert" className="alert">{error}</span>}
    </p>
  );
}
