import { priceRange, type Restaurant } from "../lib/api";
import { FOODS } from "../lib/categories";
import { cuisineLabel } from "../lib/labels";

/** Set like a menu: the name on the left, the price on the right. */
export function FoodRow({ restaurant: r, details = false, level: Name = "h3" }: {
  restaurant: Restaurant; details?: boolean; level?: "h2" | "h3";
}) {
  const kinds = [r.fish && "fish", r.meat && "meat", r.local_specialty && "local", r.vegetarian && "vegetarian", r.vegan && "vegan"]
    .filter((k): k is string => Boolean(k));
  const cuisine = cuisineLabel(r.category), labels = details ? kinds.map((k) => FOODS[k]) : [];
  return (
    <div className="food">
      <Name className="name">{r.name}</Name>
      <b className="food-price">{priceRange(r.price_min, r.price_max)}</b>
      <p className="place-meta">
        {[!labels.some((l) => l.startsWith(cuisine)) && cuisine, r.distance_m != null && `${(r.distance_m / 1000).toFixed(1)}km`, ...labels].filter(Boolean).join("　")}
        {details && r.source_url && <>　<a className="link-inline" href={r.source_url} target="_blank" rel="noreferrer">出典</a></>}
      </p>
    </div>
  );
}
