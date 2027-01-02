import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";
import { api, priceRange, type FactSource } from "../../../lib/api";
import { RouteMap } from "../../../components/AreaMap";
import { DistanceList, PlaceRow, Tags, placeKind } from "../../../components/Place";
import { Credits } from "../../../components/Credits";
import { hasShopSearch } from "../../../lib/hotpepper";
import { FoodRow } from "../../../components/FoodRow";
import { prefectureAt } from "../../../lib/kansai";
import { seasonLabel } from "../../../lib/labels";
import { SpotActions } from "../../../components/SpotActions";
import { Weather } from "../../../components/Weather";
import { LessonText } from "../../../components/LessonText";
import { GuideText } from "../../../components/GuideText";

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

/** Bundled places whose position was worked out from an address or a name on the national map. */
function positionNote(source: string): string | null {
  if (source.startsWith("https://nlftp.mlit.go.jp/isj/")) return "（国土交通省の位置参照情報を加工。住所から求めた位置なので、200mほどずれることがあります）";
  if (source.startsWith("https://maps.gsi.go.jp/")) return "（国土地理院の地図を加工。地図に書かれた名前の位置なので、200mほどずれることがあります）";
  return null;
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

  const at = spot.lat != null && spot.lng != null ? { lat: spot.lat, lng: spot.lng } : null;

  return (
    <main>
      <div className="spot">
        <div>
          {spot.image_url && (
            <figure className="spot-cover">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={spot.image_url} alt={spot.name} />
              {spot.image_license && (
                <figcaption className="credit">
                  写真: {spot.image_page_url
                    ? <a href={spot.image_page_url} target="_blank" rel="noreferrer" className="link-inline">{spot.image_license}</a>
                    : spot.image_license}
                </figcaption>
              )}
            </figure>
          )}
          <h1>{spot.name}</h1>
          <p className="muted">{[at && prefectureAt(at), placeKind(spot), season && season !== "一年中" && `${season}がおすすめ`].filter(Boolean).join("　")}</p>
          {(spot.description ?? spot.guide?.lead) && <p className="spot-text">{spot.description ?? spot.guide?.lead}</p>}
          {summary && <p className="spot-text">{summary}<br /><span className="small muted">（AIによる要約{spot.ai_confidence != null && `・信頼度 ${(spot.ai_confidence * 100).toFixed(0)}%`}）</span></p>}
          <Tags tags={spot.tags} />
          <div style={{ marginTop: "1.25rem" }}><SpotActions id={spot.id} name={spot.name} /></div>
        </div>

        <aside className="info" aria-label="訪れる前に">
          {at && <RouteMap stops={[at]} label={`${spot.name}の位置`} />}
          <dl className="facts-table">
            <div><dt>料金</dt><dd>{price ?? (spot.price_text ? null : "不明")}{spot.price_text && <p>{spot.price_text}</p>}</dd></div>
            <div><dt>営業時間</dt>
              <dd>
                {spot.hours_today ? `今日 ${spot.hours_today}` : spot.hours_note ? null : "不明"}
                {spot.hours_week.length > 1 && <p>これから1週間: {spot.hours_week.join("／")}</p>}
                {spot.hours_note && <p>{spot.hours_note}</p>}
                {(spot.hours_today || spot.hours_note) && <p className="muted">定休日や臨時の変更は、公式サイトで確認してください。</p>}
              </dd>
            </div>
            <div><dt>行き方</dt><dd>{spot.access_text ? <p>{spot.access_text}</p> : "不明"}</dd></div>
            {spot.recommended_stay_minutes != null && <div><dt>滞在の目安</dt><dd>{spot.recommended_stay_minutes}分</dd></div>}
          </dl>
          <div className="info-actions">
            {at && <a className="primary" href={`https://www.google.com/maps/dir/?api=1&destination=${at.lat},${at.lng}`} target="_blank" rel="noreferrer">経路を調べる</a>}
            {spot.official_url && <a className="fav" href={spot.official_url} target="_blank" rel="noreferrer">公式サイト</a>}
          </div>
          <div className="sources">
            <Sources facts={spot.facts} />
            {spot.source_url && <div>場所の情報: <a href={spot.source_url} target="_blank" rel="noreferrer">出典</a>{positionNote(spot.source_url)}</div>}
          </div>
        </aside>

        <div>
          {spot.guide && <GuideText guide={spot.guide} />}
          {spot.lesson && <LessonText lesson={spot.lesson} />}
          {at && <Suspense fallback={null}><Weather lat={at.lat} lng={at.lng} /></Suspense>}
          {((nearbyFood ?? []).length > 0 || (hasShopSearch && at)) && (
            <section>
              <h2>近くで食べる</h2>
              {hasShopSearch && at && <p><Link className="link-inline tap" href={`/food/search?${new URLSearchParams({ near: `${at.lat},${at.lng}`, place: spot.name })}`}>食べ放題・駐車場ありのお店を探す</Link></p>}
              <ul className="list">{(nearbyFood ?? []).slice(0, 5).map((r) => <li key={r.id}><FoodRow restaurant={r} /></li>)}</ul>
              <Credits of={(nearbyFood ?? []).slice(0, 5)} />
            </section>
          )}
        </div>
      </div>

      {near.length > 0 && (
        <section>
          <h2>近くのスポット</h2>
          <DistanceList spots={near} />
        </section>
      )}
      {(similar ?? []).length > 0 && (
        <section>
          <h2>似た場所</h2>
          <ul className="list two">{(similar ?? []).map((s) => <li key={s.id}><PlaceRow place={{ ...s, distance_m: null }} /></li>)}</ul>
        </section>
      )}
    </main>
  );
}
