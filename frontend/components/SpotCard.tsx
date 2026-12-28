import Link from "next/link";
import type { RankingItem, Spot } from "../lib/api";
import { priceRange } from "../lib/api";
import { THEMES, categoryLabel } from "../lib/categories";
import { kindLabel } from "../lib/labels";
import { Scene, kindFromName, type SceneFacts, type SceneKind } from "./Scene";

/** The place's photo, or a drawing of the kind of place it is. */
export function Picture({ src, kind, ...facts }: SceneFacts & { src?: string | null; kind?: SceneKind }) {
  // eslint-disable-next-line @next/next/no-img-element
  return src ? <img src={src} alt={facts.name} loading="lazy" decoding="async" /> : <Scene kind={kind} {...facts} />;
}

type Place = Spot | RankingItem;

/** 寺院, 温泉, … as precisely as is known. */
export const placeKind = (p: { name: string; category?: string | null; subcategory?: string | null }) =>
  kindLabel(p.subcategory) ?? kindFromName(p.name) ?? categoryLabel(p.category);

function where(p: Place): string {
  const distance = "distance_m" in p && p.distance_m != null ? `${(p.distance_m / 1000).toFixed(1)}km` : null;
  return [("prefecture" in p && p.prefecture) || null, placeKind(p), distance].filter(Boolean).join("・");
}

/** What decides whether to go: the price and whether a car is needed. Only what is known. */
function Facts({ place: p }: { place: Place }) {
  const price = priceRange(p.estimated_budget_min, p.estimated_budget_max);
  const way = p.car_free === "station" ? "駅から歩ける" : p.car_free === "transit" ? "車なしOK" : null;
  if (!price && !way) return null;
  return (
    <p className="place-facts">
      {price && <span className={price === "無料" ? "free" : undefined}>{price}</span>}
      {way && <span>{way}</span>}
    </p>
  );
}

export function Score({ value, reference }: { value?: number | null; reference?: boolean }) {
  if (value == null) return null;
  return (
    <span className="score" title={reference ? "サンプルや情報源が少ないため、参考値です" : undefined}>
      {reference && <span className="score-note">参考 </span>}{value.toFixed(0)}点
    </span>
  );
}

export function Tags({ tags }: { tags?: string[] }) {
  if (!tags?.length) return null;
  return (
    <div className="tagrow">
      {tags.slice(0, 8).map((t) => (THEMES[t] || ["絶景", "花", "桜", "紅葉", "海", "山", "温泉", "歴史"].includes(t)
        ? <Link key={t} href={`/ranking?theme=${encodeURIComponent(t)}`} className="badge official">{THEMES[t] ?? t}</Link>
        : <span key={t} className="badge">{t}</span>))}
    </div>
  );
}

/** Headings follow on from the page: h2 in a plain list, h3 inside a titled section. */
type Level = "h2" | "h3";

export function SpotCard({ spot, level: Name = "h3" }: { spot: Spot; level?: Level }) {
  return (
    <Link href={`/spots/${spot.id}`} className="place">
      <div className="place-pic"><Picture src={spot.image_url} {...spot} /></div>
      <Name className="name clamp-2">{spot.name}</Name>
      <p className="place-meta">{where(spot)}</p>
      <Facts place={spot} />
    </Link>
  );
}

export function RankingCard({ item, rank, score, text = false, level: Name = "h3" }: {
  item: RankingItem;
  /** Left out where the order is not the point. */
  rank?: number;
  /** Which score the list is ordered by, if it is worth showing. */
  score?: number; text?: boolean; level?: Level;
}) {
  return (
    <Link href={`/spots/${item.id}`} className={rank && rank <= 3 ? "place top3" : "place"}>
      <div className="place-pic">
        <Picture src={item.image_url} {...item} />
        {rank && <span className="place-rank">{rank}</span>}
      </div>
      <Name className="name clamp-2">{item.name}</Name>
      <p className="place-meta">{where(item)}</p>
      {score != null && <p className="place-meta"><Score value={score} reference={item.is_reference} /></p>}
      <Facts place={item} />
      {text && item.ai_summary && item.ai_summary !== item.name && <p className="place-text clamp-2">{item.ai_summary}</p>}
    </Link>
  );
}

/** The first place of a list, large. */
export function FeatureCard({ item }: { item: RankingItem }) {
  return (
    <Link href={`/spots/${item.id}`} className="feature top3">
      <div className="place-pic">
        <Picture src={item.image_url} {...item} />
        <span className="place-rank">1</span>
      </div>
      <h3 className="name">{item.name}</h3>
      <p className="place-meta">{where(item)}</p>
      <Facts place={item} />
      {item.ai_summary && item.ai_summary !== item.name && <p className="place-text clamp-3">{item.ai_summary}</p>}
    </Link>
  );
}

export function RankingRow({ item, rank }: { item: RankingItem; rank: number }) {
  return (
    <Link href={`/spots/${item.id}`} className="row">
      <span className="row-rank">{rank}</span>
      <div className="place-pic"><Picture src={item.image_url} {...item} /></div>
      <div>
        <h3 className="name clamp-2">{item.name}</h3>
        <p className="place-meta">{where(item)}</p>
        <Facts place={item} />
      </div>
    </Link>
  );
}

/** Nothing to show, and the one thing to do about it. */
export function Empty({ kind = "street", action, children }: {
  kind?: SceneKind; action?: [href: string, label: string]; children: React.ReactNode;
}) {
  return (
    <div className="empty">
      <Scene kind={kind} name="empty" />
      <p>{children}</p>
      {action && <Link href={action[0]} className="primary">{action[1]}</Link>}
    </div>
  );
}
