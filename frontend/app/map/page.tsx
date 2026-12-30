"use client";

import "leaflet/dist/leaflet.css";
import "leaflet.markercluster/dist/MarkerCluster.css";
import "leaflet.markercluster/dist/MarkerCluster.Default.css";
import type { LayerGroup, Map as LeafletMap } from "leaflet";
import { LocateFixed, Utensils } from "lucide-react";
import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { FilterSelect, facetOptions } from "../../components/FilterSelect";
import { browserBase, priceRange, type Facets, type RestaurantPin, type SpotPin } from "../../lib/api";
import { CATEGORIES, THEMES, categoryLabel } from "../../lib/categories";
import { distanceKm, type Point } from "../../lib/geo";
import { cuisineLabel } from "../../lib/labels";

// The best-scored pins are sent when there are more than this.
const MAX_PINS = 5000;
const RADII: [string, string][] = [["3", "3km以内"], ["10", "10km以内"], ["30", "30km以内"]];

// Map provider is fixed to Leaflet + OpenStreetMap for MVP (07: 1社に固定).
type Leaflet = typeof import("leaflet");

// Leaflet touches `window` on import, so it is loaded in the browser only.
// The cluster plugin extends the global `L`, which has to exist before it runs.
async function loadLeaflet(): Promise<Leaflet> {
  const L = (await import("leaflet")).default;
  (window as unknown as { L: Leaflet }).L = L;
  await import("leaflet.markercluster");
  return L;
}

// Built from DOM nodes, never an HTML string: names come from external data
// sources, and markup inside one must be shown as text rather than run.
function popup(title: string, meta: string, links: [text: string, href: string, external: boolean][]) {
  const box = document.createElement("div");
  const name = document.createElement("b");
  name.textContent = title;
  const info = document.createElement("div");
  info.textContent = meta;
  const row = document.createElement("div");
  row.className = "popup-links";
  for (const [text, href, external] of links) {
    const a = document.createElement("a");
    a.textContent = text;
    a.href = href;
    if (external) {
      a.target = "_blank";
      a.rel = "noreferrer";
    }
    row.append(a);
  }
  box.append(name, info, row);
  return box;
}

const directions = (p: Point): [string, string, boolean] => [
  "経路 ↗", `https://www.google.com/maps/dir/?api=1&destination=${p.lat},${p.lng}`, true,
];

const spotPopup = (s: SpotPin) =>
  popup(s.name, `${categoryLabel(s.category)}${s.trend_score != null ? `・${s.trend_score.toFixed(0)}点` : ""}`,
    [["詳細 →", `/spots/${s.id}`, false], directions(s)]);

const foodPopup = (r: RestaurantPin) => {
  const price = priceRange(r.price_min, r.price_max);
  const site: [string, string, boolean][] = r.url && /^https?:\/\//.test(r.url) ? [["サイト ↗", r.url, true]] : [];
  return popup(r.name, `${cuisineLabel(r.category)}${price ? ` ${price}` : ""}`, [...site, directions(r)]);
};

/** GET a list, again whenever the path changes; null path = nothing wanted. */
function usePins<T>(path: string | null): { data: T | null; error: string | null } {
  const [state, setState] = useState<{ path: string | null; data: T | null; error: string | null }>({
    path: null, data: null, error: null,
  });
  useEffect(() => {
    if (!path) return;
    const abort = new AbortController();
    fetch(`${browserBase()}/api/v1/${path}`, { signal: abort.signal })
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error(`HTTP ${res.status}`))))
      .then((data: T) => setState({ path, data, error: null }))
      .catch((e) => !abort.signal.aborted && setState({ path, data: null, error: String(e) }));
    return () => abort.abort();
  }, [path]);
  return path && state.path === path ? state : { data: null, error: null };
}

export default function MapPage() {
  const mapEl = useRef<HTMLDivElement>(null);
  const [view, setView] = useState<{ L: Leaflet; map: LeafletMap } | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [prefecture, setPrefecture] = useState("");
  const [category, setCategory] = useState("");
  const [theme, setTheme] = useState("");
  const [showFood, setShowFood] = useState(false);
  const [here, setHere] = useState<(Point & { accuracy: number }) | null>(null);
  const [radius, setRadius] = useState("");
  const [locating, setLocating] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const query = new URLSearchParams({ limit: String(MAX_PINS) });
  if (prefecture) query.set("prefecture", prefecture);
  const foodPath = showFood ? `restaurants/pins?${query}` : null;
  if (category) query.set("category", category);
  if (theme) query.set("theme", theme);
  const facets = usePins<Facets>("spots/facets").data;
  const spots = usePins<SpotPin[]>(`spots/pins?${query}`);
  const food = usePins<RestaurantPin[]>(foodPath);

  // Distances are worked out here in the browser; the position is never sent.
  const shownSpots = useMemo(() => within(spots.data, here, radius), [spots.data, here, radius]);
  const shownFood = useMemo(() => within(food.data, here, radius), [food.data, here, radius]);

  useEffect(() => {
    let map: LeafletMap | null = null;
    let gone = false;
    loadLeaflet().then((L) => {
      if (gone || !mapEl.current) return;
      map = L.map(mapEl.current).setView([34.6, 135.44], 8); // Kansai, with 城崎 clear of the zoom buttons on a phone
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
        maxZoom: 18,
      }).addTo(map);
      setView({ L, map });
    }).catch((e) => setLoadError(String(e)));
    return () => {
      gone = true;
      map?.remove(); // Leaflet keeps global listeners
    };
  }, []);

  useEffect(() => {
    if (!view) return;
    const { L, map } = view;
    const layer: LayerGroup = L.markerClusterGroup({ chunkedLoading: true, maxClusterRadius: 50 });
    const add = <T extends Point & { name: string }>(pins: T[], className: string, content: (pin: T) => HTMLElement) => {
      const icon = L.divIcon({ className, html: "", iconSize: [24, 24] });
      for (const pin of pins) {
        layer.addLayer(L.marker([pin.lat, pin.lng], { icon, title: pin.name, alt: pin.name })
          .bindPopup(() => content(pin)));
      }
    };
    add(shownSpots, "map-pin", spotPopup);
    add(shownFood, "map-pin food", foodPopup);
    layer.addTo(map);
    return () => { layer.remove(); };
  }, [view, shownSpots, shownFood]);

  // Move to a region once its spots have arrived. Not animated: pins swapped in
  // while the map is still moving end up missing. The bottom margin keeps pins clear of the credit.
  const fitted = useRef("");
  useEffect(() => {
    if (!view || !spots.data || fitted.current === prefecture) return;
    fitted.current = prefecture;
    if (spots.data.length > 0) {
      view.map.fitBounds(view.L.latLngBounds(spots.data.map((s) => [s.lat, s.lng])), { paddingTopLeft: [30, 30], paddingBottomRight: [30, 80], maxZoom: 13, animate: false });
    }
  }, [view, spots.data, prefecture]);

  useEffect(() => {
    if (!view || !here) return;
    const { L, map } = view;
    const km = Number(radius);
    const mark = L.layerGroup([
      L.circleMarker([here.lat, here.lng], { radius: 8, color: "#fff", weight: 3, fillColor: "#2563eb", fillOpacity: 1 })
        .bindTooltip("現在地"),
      L.circle([here.lat, here.lng], { radius: km ? km * 1000 : here.accuracy, color: "#2563eb", weight: 1, fillOpacity: 0.08 }),
    ]).addTo(map);
    map.fitBounds(L.latLng(here.lat, here.lng).toBounds((km || 5) * 2000), { animate: false });
    return () => { mark.remove(); };
  }, [view, here, radius]);

  function locate() {
    setNotice(null);
    if (!window.isSecureContext || !navigator.geolocation) {
      setNotice("現在地は、https のページ（または localhost）でだけ使えます。");
      return;
    }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        setLocating(false);
        setPrefecture(""); // the nearest places may be across the border
        fitted.current = "";
        setHere({ lat: coords.latitude, lng: coords.longitude, accuracy: coords.accuracy });
      },
      (e) => {
        setLocating(false);
        setNotice(e.code === e.PERMISSION_DENIED
          ? "現在地の利用が許可されていません。ブラウザの設定で許可してください。"
          : "現在地を取得できませんでした。");
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 }
    );
  }

  const error = loadError ?? spots.error ?? food.error;
  const capped = spots.data?.length === MAX_PINS && !radius;
  const nearest = here ? shownSpots.slice(0, 6) : [];

  return (
    <main>
      <div className="section-head">
        <h1>地図</h1>
        <span className="small muted" role="status">
          {spots.data && `${capped ? "スコア上位 " : ""}${shownSpots.length.toLocaleString()} スポット`}
          {food.data && `、飲食店 ${shownFood.length.toLocaleString()}`}
        </span>
      </div>
      <div className="filters">
        <FilterSelect label="地域" name="prefecture" value={prefecture}
          options={facetOptions(facets?.prefectures)} onChange={setPrefecture} />
        <FilterSelect label="カテゴリ" name="category" value={category}
          options={facetOptions(facets?.categories, CATEGORIES)} onChange={setCategory} />
        <FilterSelect label="テーマ" name="theme" value={theme}
          options={facetOptions(facets?.themes, THEMES)} onChange={setTheme} />
        {here && (
          <FilterSelect label="現在地から" name="radius" value={radius} all="指定なし" options={RADII} onChange={setRadius} />
        )}
        <button type="button" className={`fav ${showFood ? "on" : ""}`} aria-pressed={showFood}
          onClick={() => setShowFood(!showFood)}><Utensils size={17} />飲食店</button>
        {here ? (
          <button type="button" className="fav" onClick={() => { setHere(null); setRadius(""); }}>現在地を消す</button>
        ) : (
          <button type="button" className="fav" onClick={locate} disabled={locating}>
            {locating ? "取得中…" : <><LocateFixed size={17} />現在地</>}
          </button>
        )}
      </div>
      {notice && <p className="small" role="alert">{notice}</p>}
      {error && <p className="muted small">地図データの取得に失敗しました: {error}</p>}
      {spots.data && shownSpots.length === 0 && <p className="muted small">条件に合うスポットがありません。</p>}
      <div ref={mapEl} className="map" role="region" aria-label="スポットの地図" />
      <p className="small muted" style={{ marginTop: "0.75rem" }}>数字の丸は近くの場所のまとまりです。タップで拡大、ピンのタップで詳細へ。</p>

      {nearest.length > 0 && here && (
        <section>
          <h2>現在地から近い順（直線距離）</h2>
          <ul className="list two">
            {nearest.map((s) => (
              <li key={s.id}>
                <Link href={`/spots/${s.id}`} className="distance">
                  <span className="distance-km">{distanceKm(here, s).toFixed(1)}<small>km</small></span>
                  <h3 className="name">{s.name}</h3>
                  <p className="place-meta">{categoryLabel(s.category)}</p>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
    </main>
  );
}

/** With a position: nearest first, and only those within the radius if one is set. */
function within<T extends Point>(pins: T[] | null, here: Point | null, radius: string): T[] {
  if (!pins || !here) return pins ?? [];
  const limit = Number(radius) || Infinity;
  return pins
    .map((pin) => ({ pin, km: distanceKm(here, pin) }))
    .filter(({ km }) => km <= limit)
    .sort((a, b) => a.km - b.km)
    .map(({ pin }) => pin);
}
