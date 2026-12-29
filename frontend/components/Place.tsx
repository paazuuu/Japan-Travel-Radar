import Link from "next/link";
import type { RankingItem, Spot } from "../lib/api";
import { priceRange } from "../lib/api";
import { THEMES, categoryLabel } from "../lib/categories";
import { kindFromName } from "../lib/kinds";
import { kindLabel } from "../lib/labels";
import { Locator } from "./AreaMap";

type Place = Spot | RankingItem;
/** Headings follow on from the page: h2 in a plain list, h3 inside a titled section. */
type Level = "h2" | "h3";

/** 寺院, 温泉, … as precisely as is known. */
export const placeKind = (p: { name: string; category?: string | null; subcategory?: string | null }) =>
  kindLabel(p.subcategory) ?? kindFromName(p.name) ?? categoryLabel(p.category);

/** What decides whether to go: the price and whether a car is needed. Only what is known. */
export function Facts({ place: p }: { place: Place }) {
  const price = priceRange(p.estimated_budget_min, p.estimated_budget_max);
  const way = p.car_free === "station" ? "駅から歩ける" : p.car_free === "transit" ? "車なしで行ける" : null;
  if (!price && !way) return null;
  return <p className="place-facts">{price && <b>{price}</b>}{way && <span>{way}</span>}</p>;
}

/** One place in a list. Its own photo, or where it is; never a picture of something else. */
export function PlaceRow({ place: p, rank, score, text = false, level: Name = "h3" }: {
  place: Place;
  /** Left out where the order is not the point. */
  rank?: number;
  /** Which score the list is ordered by, if it is worth showing. */
  score?: number; text?: boolean; level?: Level;
}) {
  const distance = "distance_m" in p && p.distance_m != null ? `${(p.distance_m / 1000).toFixed(1)}km` : null;
  const prefecture = "prefecture" in p ? p.prefecture : null;
  const summary = text && p.ai_summary && p.ai_summary !== p.name ? p.ai_summary : null;
  return (
    <Link href={`/spots/${p.id}`} className={rank ? "row ranked" : "row"}>
      {rank && <span className="row-rank">{rank}</span>}
      <span className="row-pic">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        {p.image_url ? <img src={p.image_url} alt="" loading="lazy" decoding="async" /> : <Locator lat={p.lat} lng={p.lng} prefecture={prefecture} />}
      </span>
      <div className="row-main">
        <Name className="name">{p.name}</Name>
        <p className="place-meta">{[prefecture, placeKind(p), distance].filter(Boolean).join("　")}</p>
        {summary && <p className="place-text clamp-2">{summary}</p>}
      </div>
      <div className="row-side">
        <Facts place={p} />
        {score != null && <p className="score"><b>{score.toFixed(0)}</b>点</p>}
      </div>
    </Link>
  );
}

/** Places by how far away they are, nearest first. */
export function DistanceList({ spots }: { spots: Spot[] }) {
  return (
    <ul className="list two">
      {spots.map((s) => (
        <li key={s.id}>
          <Link href={`/spots/${s.id}`} className="distance">
            <span className="distance-km">{((s.distance_m ?? 0) / 1000).toFixed(1)}<small>km</small></span>
            <h3 className="name">{s.name}</h3>
            <span className="place-facts"><b>{priceRange(s.estimated_budget_min, s.estimated_budget_max)}</b></span>
            <p className="place-meta">{placeKind(s)}{s.car_free === "station" && "　駅から歩ける"}</p>
          </Link>
        </li>
      ))}
    </ul>
  );
}

export function Tags({ tags }: { tags?: string[] }) {
  if (!tags?.length) return null;
  return (
    <p className="tags">
      {tags.slice(0, 8).map((t) => (THEMES[t] || ["絶景", "花", "桜", "紅葉", "海", "山", "温泉", "歴史"].includes(t)
        ? <Link key={t} href={`/ranking?theme=${encodeURIComponent(t)}`} className="link-inline tap">{THEMES[t] ?? t}</Link>
        : <span key={t}>{t}</span>))}
    </p>
  );
}

/** Nothing to show, and the one thing to do about it. */
export function Empty({ action, children }: { action?: [href: string, label: string]; children: React.ReactNode }) {
  return (
    <div className="empty">
      <p>{children}</p>
      {action && <Link href={action[0]} className="primary">{action[1]}</Link>}
    </div>
  );
}
