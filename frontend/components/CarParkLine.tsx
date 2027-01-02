import type { CarPark } from "../lib/api";

/** Where to leave the car nearby; a shopping centre's is free only under its own conditions. */
export function CarParkLine({ park: p }: { park: CarPark }) {
  const day = p.as_of.split("-").map(Number);
  const facts = [p.fee ?? "料金は公式の案内で確認", p.free, p.hours, p.capacity && `${p.capacity.toLocaleString()}台`, p.note].filter(Boolean);
  return (
    <p className="place-meta">
      近くの駐車場: <a className="link-inline" href={p.url ?? p.source_url} target="_blank" rel="noreferrer">{p.name}</a>
      （{Math.round(p.distance_m / 10) * 10}m{p.kind === "mall" && "・商業施設"}）　{facts.join("。")}（{day[0]}年{day[1]}月時点）
    </p>
  );
}
