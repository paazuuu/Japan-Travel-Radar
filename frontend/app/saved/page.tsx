"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Scene } from "../../components/Scene";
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

  const SpotList = ({ list, empty }: { list: SavedSpot[]; empty: string }) =>
    list.length === 0 ? <p className="muted">{empty}</p> : (
      <ul className="columns">
        {list.map((s) => (
          <li key={s.id}>
            <Link href={`/spots/${s.id}`} className="row plain">
              <div className="place-pic"><Scene name={s.name} /></div><h3>{s.name}</h3>
            </Link>
          </li>
        ))}
      </ul>
    );

  return (
    <main>
      <h1>保存済み</h1>

      <h2>お気に入り</h2>
      <SpotList list={favorites} empty="スポットのページで「お気に入り」を押すと、ここに並びます。" />

      <h2>最近見たスポット</h2>
      <SpotList list={recent} empty="まだありません。" />

      <h2>保存した旅プラン</h2>
      {plans.length === 0 ? (
        <p className="muted">まだありません。<Link href="/planner" className="link-inline">旅プランを作る</Link></p>
      ) : (
        <div className="grid" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(280px, 1fr))" }}>
          {plans.map((p) => (
            <div key={p.id} className="card">
              <Link href={`/planner?plan=${p.id}`} className="title">{p.origin} のプラン</Link>
              <div className="small muted">{p.summary}</div>
              <button className="fav" style={{ marginTop: "auto", alignSelf: "flex-start" }} onClick={() => drop(p.id)}>削除</button>
            </div>
          ))}
        </div>
      )}

      <p className="note" style={{ marginTop: "2.5rem" }}>
        {signedIn
          ? "お気に入りと保存プランはアカウントに保存され、他の端末でも見られます。履歴はこの端末だけに保存されます。"
          : <>この端末のブラウザに保存されています。<Link href="/login" className="link-inline">ログイン</Link>すると、お気に入りと保存プランを他の端末でも見られます。</>}
      </p>
    </main>
  );
}
