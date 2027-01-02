import { priceRange, type Restaurant } from "../lib/api";
import { cuisineLabel } from "../lib/labels";
import { CarParkLine } from "./CarParkLine";

const month = (iso: string) => `${Number(iso.slice(0, 4))}年${Number(iso.slice(5, 7))}月`;

/** Set like a menu: the name on the left, the price on the right. */
export function FoodRow({ restaurant: r, details = false, level: Name = "h3" }: {
  restaurant: Restaurant; details?: boolean; level?: "h2" | "h3";
}) {
  const price = priceRange(r.price_min, r.price_max);
  const where = r.distance_m != null ? `${(r.distance_m / 1000).toFixed(1)}km` : r.prefecture;
  const looked = r.license_note?.endsWith("を確認");   // its page is about this very place, and access_text is an address
  const guide = r.license_note?.endsWith("のページを確認") ? "観光サイトの案内" : "お店のページ";
  const place = r.lat != null && r.lng != null ? `${r.lat},${r.lng}` : looked && r.access_text && `${r.name} ${r.access_text}`;
  return (
    <div className="food">
      <Name className="name">{r.name}</Name>
      {price ? <b className="food-price">{price}</b> : <span className="food-price muted">料金不明</span>}
      <p className="place-meta">
        {[cuisineLabel(r.category), r.buffet && "食べ放題", where, r.hours_today && (r.hours_today === "休み" ? "今日は休み" : `今日\u00a0${r.hours_today}`)].filter(Boolean).join("　")}
      </p>
      {details && (
        <>
          {r.description && <p className="place-text clamp-3">{r.description}</p>}
          {r.price_text && r.price_text.length > 8 && <p className="place-meta">{r.price_text}</p>}
          {r.access_text && <p className="place-meta">{r.access_text}</p>}
          {r.parking_text && <p className="place-meta">お店の駐車場: {r.parking_text}</p>}
          {r.car_park && r.parking !== "own" && <CarParkLine park={r.car_park} />}
          <p className="facts-line">
            {r.official_url && <a className="link-inline tap" href={r.official_url} target="_blank" rel="noreferrer">公式サイト</a>}
            {looked && r.source_url && r.source_url !== r.official_url && <a className="link-inline tap" href={r.source_url} target="_blank" rel="noreferrer">{guide}</a>}
            {place && (
              <a className="link-inline tap" href={`https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(place)}`} target="_blank" rel="noreferrer">経路</a>
            )}
            {r.lat != null && r.lng != null && !r.car_park && r.parking !== "own" && (
              <a className="link-inline tap" href={`https://www.google.com/maps/search/${encodeURIComponent("駐車場")}/@${r.lat},${r.lng},17z`} target="_blank" rel="noreferrer">周りの駐車場</a>
            )}
            {r.as_of && <span>{month(r.as_of)}時点の情報</span>}
          </p>
        </>
      )}
    </div>
  );
}
