import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";
import { api, priceRange, type FactSource } from "../../../lib/api";
import { categoryLabel } from "../../../lib/categories";
import { SpotCard, Tags, Thumb } from "../../../components/SpotCard";
import { SpotActions } from "../../../components/SpotActions";
import { Weather } from "../../../components/Weather";

const FACT_LABELS: Record<string, string> = {
  about: "説明", price: "料金", price_text: "料金", hours: "営業時間", access: "アクセス", website: "公式サイト",
};

/** Credits for the collected values, with how old they are when the source says so. */
function Sources({ facts }: { facts: Record<string, FactSource | undefined> }) {
  const byUrl = new Map<string, { fact: FactSource; labels: string[] }>();
  for (const [key, label] of Object.entries(FACT_LABELS)) {
    const fact = facts[key];
    if (!fact?.url) continue;
    const entry = byUrl.get(fact.url) ?? { fact, labels: [] };
    if (!entry.labels.includes(label)) entry.labels.push(label);
    byUrl.set(fact.url, entry);
  }
  return [...byUrl.values()].map(({ fact, labels }) => {
    const [year, month] = fact.as_of?.split("-") ?? [];
    return (
      <div key={fact.url} className="small muted">
        {labels.join("・")}の出典: <a href={fact.url!} target="_blank" rel="noreferrer" className="link-inline">{fact.source}</a>
        {year && ` ${year}年${Number(month)}月時点`}
      </div>
    );
  });
}

export default async function SpotDetail({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  await connection();
  const { id } = await params;
  const spot = await api.spot(id);

  if (!spot) {
    return (
      <main>
        <p className="muted">スポットが見つかりませんでした。</p>
        <Link className="link" href="/">← Home</Link>
      </main>
    );
  }

  const [similar, nearbySpots, nearbyFood] = await Promise.all([
    api.similarSpots(spot.id, 6),
    spot.lat != null && spot.lng != null ? api.nearbySpots(spot.lat, spot.lng, 5000) : Promise.resolve([]),
    spot.lat != null && spot.lng != null ? api.nearbyRestaurants(spot.lat, spot.lng, "&radius=5000") : Promise.resolve([]),
  ]);

  return (
    <main>
      <Link className="small muted" href="/">← Home</Link>
      <div style={{ margin: "0.5rem 0" }}>
        <Thumb src={spot.image_url} alt={spot.name} />
        {spot.image_url && spot.image_license && (
          <div className="small muted">
            写真: {spot.image_page_url
              ? <a href={spot.image_page_url} target="_blank" rel="noreferrer" className="link-inline">{spot.image_license}</a>
              : spot.image_license}
          </div>
        )}
      </div>
      <div className="section-head">
        <h1>{spot.name}</h1>
        {spot.trend_score != null && <span className="badge hot">🔥 {spot.trend_score.toFixed(0)}</span>}
      </div>
      <div className="meta">
        {categoryLabel(spot.category)}{spot.subcategory ? ` / ${spot.subcategory}` : ""}
        {spot.best_season ? ` · おすすめ: ${spot.best_season}` : ""}
      </div>

      {spot.ai_summary && (
        <p>
          {spot.ai_summary} <span className="badge ai">AI要約{spot.ai_confidence != null ? ` (信頼度 ${(spot.ai_confidence * 100).toFixed(0)}%)` : ""}</span>
        </p>
      )}
      {spot.description && spot.description !== spot.ai_summary && <p className="muted">{spot.description}</p>}

      <Tags tags={spot.tags} />

      <SpotActions id={spot.id} name={spot.name} />

      <div className="card" style={{ marginTop: "1rem" }}>
        <div className="meta">滞在目安: {spot.recommended_stay_minutes ?? "—"} 分</div>
        <div className="meta">予算: {priceRange(spot.estimated_budget_min, spot.estimated_budget_max) ?? "—"}</div>
        {spot.price_text && <div className="small muted">{spot.price_text}</div>}
        <div className="meta">
          営業時間: {spot.hours_today ? `今日 ${spot.hours_today}` : spot.hours_note ? "" : "—"}
        </div>
        {spot.hours_week.length > 1 && <div className="small muted">これから1週間: {spot.hours_week.join("／")}</div>}
        {spot.hours_note && <div className="small muted">{spot.hours_note}</div>}
        {(spot.hours_today || spot.hours_note) && (
          <div className="small muted">定休日や臨時の変更は、公式サイトで確認してください。</div>
        )}
        <div className="meta">アクセス: {spot.access_text ?? "—"}</div>
        <Sources facts={spot.facts} />
        <div className="tagrow">
          {spot.official_url && <a className="badge official" href={spot.official_url} target="_blank" rel="noreferrer">公式サイト</a>}
          {spot.source_url && <a className="badge" href={spot.source_url} target="_blank" rel="noreferrer">出典</a>}
          <Link className="badge ai" href={`/content?spot=${spot.id}`}>中国語コンテンツ生成</Link>
        </div>
      </div>

      {spot.lat != null && spot.lng != null && (
        <Suspense fallback={null}>
          <Weather lat={spot.lat} lng={spot.lng} />
        </Suspense>
      )}

      {(similar ?? []).length > 0 && (
        <>
          <h2>似たスポット</h2>
          <p className="small muted">AIタグ・旅行タイプ・カテゴリが近いスポットです。</p>
          <div className="grid">
            {(similar ?? []).map((s) => <SpotCard key={s.id} spot={s} />)}
          </div>
        </>
      )}

      <h2>近くのグルメ</h2>
      <div className="grid">
        {(nearbyFood ?? []).slice(0, 6).map((r) => (
          <div key={r.id} className="card">
            <div className="title">{r.name}</div>
            <div className="meta">{r.category ?? "—"} · {(r.distance_m! / 1000).toFixed(1)}km</div>
          </div>
        ))}
      </div>

      <h2>近くのスポット</h2>
      <div className="grid">
        {(nearbySpots ?? []).filter((s) => s.id !== spot.id).slice(0, 6).map((s) => (
          <Link key={s.id} href={`/spots/${s.id}`} className="card">
            <div className="title">{s.name}</div>
            <div className="meta">{categoryLabel(s.category)} · {(s.distance_m! / 1000).toFixed(1)}km</div>
          </Link>
        ))}
      </div>
    </main>
  );
}
