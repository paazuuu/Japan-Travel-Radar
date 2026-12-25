import Link from "next/link";
import type { RankingItem, Spot } from "../lib/api";
import { priceRange } from "../lib/api";
import { categoryLabel } from "../lib/categories";

// Image thumbnail with a graceful gradient fallback when no image_url exists.
export function Thumb({ src, alt, emoji = "🗾" }: { src?: string | null; alt: string; emoji?: string }) {
  if (src) {
    // eslint-disable-next-line @next/next/no-img-element
    return <img className="thumb" src={src} alt={alt} loading="lazy" />;
  }
  return <div className="thumb thumb-ph" aria-hidden="true">{emoji}</div>;
}

export function ScoreBadge({ score, reference }: { score?: number | null; reference?: boolean }) {
  if (score == null) return null;
  return (
    <span className={`badge ${reference ? "ref" : "hot"}`} title={reference ? "参考値 (サンプル/情報源が少ない)" : "Trend Score"}>
      🔥 {score.toFixed(0)}{reference ? " 参考" : ""}
    </span>
  );
}

export function Tags({ tags }: { tags?: string[] }) {
  if (!tags || tags.length === 0) return null;
  return (
    <div className="tagrow">
      {tags.slice(0, 5).map((t) => (
        <span key={t} className="badge">#{t}</span>
      ))}
    </div>
  );
}

export function SpotCard({ spot }: { spot: Spot }) {
  return (
    <Link href={`/spots/${spot.id}`} className="card">
      <Thumb src={spot.image_url} alt={spot.name} />
      <div className="section-head">
        <span className="title clamp-2">{spot.name}</span>
        <ScoreBadge score={spot.trend_score} />
      </div>
      <div className="meta">
        {categoryLabel(spot.category)}
        {spot.distance_m != null ? ` · ${(spot.distance_m / 1000).toFixed(1)}km` : ""}
        {spot.best_season ? ` · ${spot.best_season}` : ""}
      </div>
      {spot.ai_summary && (
        <div className="small muted clamp-3">
          <span className="badge ai" style={{ marginRight: "0.35rem" }}>AI</span>
          {spot.ai_summary}
        </div>
      )}
      <div className="meta">予算 {priceRange(spot.estimated_budget_min, spot.estimated_budget_max) ?? "—"}</div>
      <Tags tags={spot.tags} />
    </Link>
  );
}

export function RankingCard({ item, rank }: { item: RankingItem; rank: number }) {
  const itemPrice = priceRange(item.estimated_budget_min, item.estimated_budget_max);
  return (
    <Link href={`/spots/${item.id}`} className="card">
      <Thumb src={item.image_url} alt={item.name} />
      <div className="section-head">
        <span className="title clamp-2">{rank}. {item.name}</span>
        <ScoreBadge score={item.trend_score} reference={item.is_reference} />
      </div>
      <div className="meta">{[item.prefecture, categoryLabel(item.category)].filter(Boolean).join(" · ")}</div>
      {itemPrice && <div className="meta">予算 {itemPrice}</div>}
      {item.ai_summary && <div className="small muted clamp-3">{item.ai_summary}</div>}
      <div className="small muted">成長 {item.growth_score.toFixed(0)} · 季節 {item.seasonality_score.toFixed(0)} · 新規 {item.novelty_score.toFixed(0)}</div>
      <div className="bar"><span style={{ width: `${Math.min(100, item.trend_score)}%` }} /></div>
    </Link>
  );
}
