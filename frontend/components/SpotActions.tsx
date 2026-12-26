"use client";

import { Heart, Share2 } from "lucide-react";
import { useEffect, useState } from "react";
import { CHANGED, isFavorite, pushRecent, toggleFavorite } from "../lib/store";

export function SpotActions({ id, name }: { id: string; name: string }) {
  const [fav, setFav] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    pushRecent({ id, name });
    const refresh = () => setFav(isFavorite(id));
    refresh();
    window.addEventListener(CHANGED, refresh);
    return () => window.removeEventListener(CHANGED, refresh);
  }, [id, name]);

  async function share() {
    const url = typeof window !== "undefined" ? window.location.href : "";
    const data = { title: name, text: `${name} — Japan Travel AI Radar`, url };
    try {
      if (navigator.share) {
        await navigator.share(data);
      } else {
        await navigator.clipboard.writeText(url);
        setMsg("リンクをコピーしました");
        setTimeout(() => setMsg(null), 2000);
      }
    } catch {
      /* user cancelled */
    }
  }

  return (
    <div className="tagrow">
      <button
        className={`fav ${fav ? "on" : ""}`}
        aria-pressed={fav}
        onClick={() => setFav(toggleFavorite({ id, name }))}
      >
        <Heart size={17} fill={fav ? "currentColor" : "none"} />{fav ? "お気に入り済み" : "お気に入り"}
      </button>
      <button className="fav" onClick={share}><Share2 size={17} />共有</button>
      {msg && <span className="small muted" style={{ alignSelf: "center" }}>{msg}</span>}
    </div>
  );
}
