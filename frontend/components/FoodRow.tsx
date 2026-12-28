import { priceRange, type Restaurant } from "../lib/api";
import { FOODS } from "../lib/categories";
import { cuisineLabel } from "../lib/labels";
import { foodKind } from "./Scene";
import { Picture } from "./SpotCard";

export function FoodRow({ restaurant: r, details = false, level: Name = "h3" }: {
  restaurant: Restaurant; details?: boolean; level?: "h2" | "h3";
}) {
  const kinds = [r.fish && "fish", r.meat && "meat", r.local_specialty && "local", r.vegetarian && "vegetarian", r.vegan && "vegan"]
    .filter((k): k is string => Boolean(k));
  return (
    <div className="row plain">
      <div className="place-pic"><Picture src={r.image_url} name={r.name} kind={foodKind(r.category)} /></div>
      <div>
        <Name className="name clamp-2">{r.name}</Name>
        <p className="place-meta">
          {[cuisineLabel(r.category), priceRange(r.price_min, r.price_max), r.distance_m != null && `${(r.distance_m / 1000).toFixed(1)}km`].filter(Boolean).join("・")}
          {details && r.source_url && <> <a className="link-inline" href={r.source_url} target="_blank" rel="noreferrer">出典</a></>}
        </p>
        {details && kinds.length > 0 && (
          <div className="tagrow">{kinds.map((k) => <span key={k} className="badge">{FOODS[k]}</span>)}</div>
        )}
      </div>
    </div>
  );
}
