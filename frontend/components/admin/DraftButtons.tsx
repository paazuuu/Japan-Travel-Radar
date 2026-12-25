"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { reviewDraft } from "../../app/admin/actions";

export function DraftButtons({ spotId, platform, status }: { spotId: string; platform: string; status: string }) {
  const router = useRouter();
  const [busy, startTransition] = useTransition();
  const [error, setError] = useState<string | null>(null);
  const decide = (approve: boolean) =>
    startTransition(async () => {
      const result = await reviewDraft(spotId, platform, approve);
      setError(result.ok ? null : result.message);
      if (result.ok) router.refresh();
    });
  return (
    <div className="tagrow">
      <button className="fav" disabled={busy || status === "approved"} onClick={() => decide(true)}>承認する</button>
      <button className="fav" disabled={busy || status === "rejected"} onClick={() => decide(false)}>却下する</button>
      {error && <span role="alert" className="alert">{error}</span>}
    </div>
  );
}
