import type { Metadata } from "next";
import { Clock, ExternalLink, Hourglass, MapPin, TrainFront, Wallet } from "lucide-react";
import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";
import { api, priceRange, type FactSource } from "../../../lib/api";
import { Picture, SpotCard, Tags, placeKind } from "../../../components/SpotCard";
import { FoodRow } from "../../../components/FoodRow";
import { seasonLabel } from "../../../lib/labels";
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
      <div key={fact.url}>
        {labels.join("・")}の出典: <a href={fact.url!} target="_blank" rel="noreferrer">{fact.source}</a>
        {year && ` ${year}年${Number(month)}月時点`}
      </div>
    );
  });
}

export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
  const spot = await api.spot((await params).id);
  if (!spot) return { title: "スポットが見つかりません", robots: { index: false } };
  const facts = [placeKind(spot), priceRange(spot.estimated_budget_min, spot.estimated_budget_max)].filter(Boolean).join("・");
  const text = (spot.description ?? spot.ai_summary ?? "").replace(/\s+/g, " ");
  const description = `${facts}。${text}`.slice(0, 120);
  const images = [spot.image_url ?? "/og.png"];
  return { title: spot.name, description, openGraph: { title: spot.name, description, type: "article", images } };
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
        <Link className="link-inline" href="/">ホームへ戻る</Link>
      </main>
    );
  }

  const [similar, nearbySpots, nearbyFood] = await Promise.all([
    api.similarSpots(spot.id, 6),
    spot.lat != null && spot.lng != null ? api.nearbySpots(spot.lat, spot.lng, 5000, 9) : Promise.resolve([]),
    spot.lat != null && spot.lng != null ? api.nearbyRestaurants(spot.lat, spot.lng, "&radius=5000") : Promise.resolve([]),
  ]);

  const near = (nearbySpots ?? []).filter((s) => s.id !== spot.id).slice(0, 8);
  const price = priceRange(spot.estimated_budget_min, spot.estimated_budget_max);
  const season = seasonLabel(spot.best_season);
  const summary = spot.ai_summary && spot.ai_summary !== spot.name && !spot.description?.startsWith(spot.ai_summary.replace(/…$/, ""))
    ? spot.ai_summary : null;

  return (
    <main>
      <div className="spot">
        <div>
          <div className="spot-cover"><Picture src={spot.image_url} {...spot} /></div>
          {spot.image_url && spot.image_license && (
            <p className="credit">
              写真: {spot.image_page_url
                ? <a href={spot.image_page_url} target="_blank" rel="noreferrer" className="link-inline">{spot.image_license}</a>
                : spot.image_license}
            </p>
          )}
          <h1>{spot.name}</h1>
          <p className="muted">{[placeKind(spot), season && `${season}がおすすめ`].filter(Boolean).join("・")}</p>
          {spot.description && <p className="spot-text">{spot.description}</p>}
          {summary && <p className="spot-text"><span className="badge ai" title={spot.ai_confidence != null ? `信頼度 ${(spot.ai_confidence * 100).toFixed(0)}%` : undefined}>AI要約</span> {summary}</p>}
          <Tags tags={spot.tags} />
          <div style={{ marginTop: "1.25rem" }}><SpotActions id={spot.id} name={spot.name} /></div>
          {spot.lat != null && spot.lng != null && (
            <Suspense fallback={null}><Weather lat={spot.lat} lng={spot.lng} /></Suspense>
          )}
        </div>

        <aside className="panel info" aria-label="訪れる前に">
          <dl>
            <div><dt><Wallet size={22} />料金</dt><dd>{price ?? "不明"}{spot.price_text && <p>{spot.price_text}</p>}</dd></div>
            <div><dt><Clock size={22} />営業時間</dt>
              <dd>
                {spot.hours_today ? `今日 ${spot.hours_today}` : spot.hours_note ? null : "不明"}
                {spot.hours_week.length > 1 && <p>これから1週間: {spot.hours_week.join("／")}</p>}
                {spot.hours_note && <p>{spot.hours_note}</p>}
                {(spot.hours_today || spot.hours_note) && <p>定休日や臨時の変更は、公式サイトで確認してください。</p>}
              </dd>
            </div>
            <div><dt><TrainFront size={22} />行き方</dt><dd>{spot.access_text ? <p style={{ marginTop: 0, color: "var(--ink)" }}>{spot.access_text}</p> : "不明"}</dd></div>
            {spot.recommended_stay_minutes != null && <div><dt><Hourglass size={22} />滞在の目安</dt><dd>{spot.recommended_stay_minutes}分</dd></div>}
          </dl>
          <div className="info-actions">
            {spot.lat != null && spot.lng != null && (
              <a className="primary" href={`https://www.google.com/maps/dir/?api=1&destination=${spot.lat},${spot.lng}`} target="_blank" rel="noreferrer"><MapPin size={18} />経路を調べる</a>
            )}
            {spot.official_url && <a className="fav" href={spot.official_url} target="_blank" rel="noreferrer">公式サイト<ExternalLink size={15} /></a>}
          </div>
          <div className="sources">
            <Sources facts={spot.facts} />
            {spot.source_url && <div>場所の情報: <a href={spot.source_url} target="_blank" rel="noreferrer">出典</a></div>}
          </div>
        </aside>
      </div>

      {(nearbyFood ?? []).length > 0 && (
        <section>
          <h2>近くで食べる</h2>
          <ul className="columns">{(nearbyFood ?? []).slice(0, 6).map((r) => <li key={r.id}><FoodRow restaurant={r} /></li>)}</ul>
        </section>
      )}
      {near.length > 0 && (
        <section>
          <h2>近くのスポット</h2>
          <div className="rail">{near.map((s) => <SpotCard key={s.id} spot={s} />)}</div>
        </section>
      )}
      {(similar ?? []).length > 0 && (
        <section>
          <h2>似た雰囲気のスポット</h2>
          <div className="rail">{(similar ?? []).map((s) => <SpotCard key={s.id} spot={{ ...s, distance_m: null }} />)}</div>
        </section>
      )}
    </main>
  );
}
