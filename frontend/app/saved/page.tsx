"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  CHANGED, getFavorites, getPlans, getRecent, getToken, removePlan,
  type SavedPlan, type SavedSpot,
} from "../../lib/store";

export default function SavedPage() {
  const [favorites, setFavorites] = useState<SavedSpot[]>([]);
  const [recent, setRecent] = useState<SavedSpot[]>([]);
  const [plans, setPlans] = useState<SavedPlan[]>([]);
  const [signedIn, setSignedIn] = useState(false);

  useEffect(() => {
    const refresh = () => {
      setFavorites(getFavorites());
      setRecent(getRecent());
      setPlans(getPlans());
      setSignedIn(getToken() !== null);
    };
    refresh();
    window.addEventListener(CHANGED, refresh);
    return () => window.removeEventListener(CHANGED, refresh);
  }, []);

  function drop(id: string) {
    removePlan(id);
    setPlans(getPlans());
  }

  const SpotList = ({ list }: { list: SavedSpot[] }) =>
    list.length === 0 ? (
      <p className="muted small">まだありません。</p>
    ) : (
      <div className="grid">
        {list.map((s) => (
          <Link key={s.id} href={`/spots/${s.id}`} className="card">
            <div className="title">{s.name}</div>
          </Link>
        ))}
      </div>
    );

  return (
    <main>
      <h1>保存済み</h1>

      <h2>⭐ お気に入り</h2>
      <SpotList list={favorites} />

      <h2>🕘 最近見たスポット</h2>
      <SpotList list={recent} />

      <h2>🧳 保存した旅行プラン</h2>
      {plans.length === 0 ? (
        <p className="muted small">プランはまだありません。<Link href="/planner">プランを作成</Link>して保存できます。</p>
      ) : (
        <div className="grid">
          {plans.map((p) => (
            <div key={p.id} className="card">
              <Link href={`/planner?plan=${p.id}`} className="title">{p.origin} のプラン</Link>
              <div className="small muted">{p.summary}</div>
              <button className="fav" onClick={() => drop(p.id)}>削除</button>
            </div>
          ))}
        </div>
      )}

      <p className="small muted" style={{ marginTop: "1.5rem" }}>
        {signedIn
          ? "※ お気に入りと保存プランはアカウントに保存され、他の端末でも見られます。履歴はこの端末だけに保存されます。"
          : <>※ この端末のブラウザに保存されています。<Link href="/login">ログイン</Link>すると、お気に入りと保存プランを他の端末でも見られます。</>}
      </p>
    </main>
  );
}
