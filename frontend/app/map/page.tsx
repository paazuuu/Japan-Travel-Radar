"use client";

import "leaflet/dist/leaflet.css";
import "leaflet.markercluster/dist/MarkerCluster.css";
import "leaflet.markercluster/dist/MarkerCluster.Default.css";
import type { LayerGroup, Map as LeafletMap } from "leaflet";
import { useEffect, useRef, useState } from "react";
import { browserBase, type SpotPin } from "../../lib/api";
import { CATEGORIES } from "../../lib/categories";

// The best-scored pins are sent when there are more than this.
const MAX_PINS = 5000;

// Map provider is fixed to Leaflet + OpenStreetMap for MVP (07: 1社に固定).

// Leaflet touches `window` on import, so it is loaded in the browser only.
// The cluster plugin extends the global `L`, which has to exist before it runs.
async function loadLeaflet() {
  const L = (await import("leaflet")).default;
  (window as unknown as { L: typeof L }).L = L;
  await import("leaflet.markercluster");
  return L;
}

// Built from DOM nodes, never an HTML string: names come from external data
// sources, and markup inside one must be shown as text rather than run.
function popupFor(pin: SpotPin): HTMLElement {
  const box = document.createElement("div");
  const name = document.createElement("b");
  name.textContent = pin.name;
  const meta = document.createElement("div");
  const label = CATEGORIES.find(([c]) => c && c === pin.category)?.[1] ?? pin.category ?? "";
  meta.textContent = `${label}${pin.trend_score != null ? ` 🔥 ${pin.trend_score.toFixed(0)}` : ""}`;
  const link = document.createElement("a");
  link.href = `/spots/${pin.id}`;
  link.textContent = "詳細 →";
  box.append(name, meta, link);
  return box;
}

export default function MapPage() {
  const mapEl = useRef<HTMLDivElement>(null);
  const mapRef = useRef<LeafletMap | null>(null);
  const layerRef = useRef<LayerGroup | null>(null);
  const [category, setCategory] = useState("");
  const [count, setCount] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const abort = new AbortController();
    (async () => {
      try {
        setError(null);
        const query = `?limit=${MAX_PINS}${category ? `&category=${category}` : ""}`;
        const [L, res] = await Promise.all([
          loadLeaflet(),
          fetch(`${browserBase()}/api/v1/spots/pins${query}`, { signal: abort.signal }),
        ]);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const pins: SpotPin[] = await res.json();
        if (abort.signal.aborted || !mapEl.current) return;

        if (!mapRef.current) {
          mapRef.current = L.map(mapEl.current).setView([34.75, 135.5], 8); // Kansai
          L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
            attribution:
              '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
            maxZoom: 18,
          }).addTo(mapRef.current);
        }
        layerRef.current?.remove();
        const layer = L.markerClusterGroup({ chunkedLoading: true, maxClusterRadius: 50 });
        const icon = L.divIcon({ className: "map-pin", html: "", iconSize: [18, 18] });
        layer.addLayers(
          pins.map((pin) =>
            L.marker([pin.lat, pin.lng], { icon, title: pin.name, alt: pin.name }).bindPopup(() =>
              popupFor(pin)
            )
          )
        );
        layerRef.current = layer.addTo(mapRef.current);
        setCount(pins.length);
      } catch (e) {
        if (!abort.signal.aborted) setError(String(e));
      }
    })();
    return () => abort.abort();
  }, [category]);

  // Leaflet keeps global listeners, so release the map when leaving the page.
  useEffect(
    () => () => {
      mapRef.current?.remove();
      mapRef.current = null;
      layerRef.current = null;
    },
    []
  );

  return (
    <main>
      <div className="section-head">
        <h1>地図</h1>
        <span className="small muted">{count == null ? "" : `${count === MAX_PINS ? "スコア上位 " : ""}${count.toLocaleString()} スポット`}</span>
      </div>
      <div className="tabs" role="group" aria-label="カテゴリ">
        {CATEGORIES.map(([c, label]) => (
          <button
            key={c || "all"}
            type="button"
            aria-pressed={c === category}
            onClick={() => setCategory(c)}
            className={c === category ? "active" : ""}
          >
            {label}
          </button>
        ))}
      </div>
      {error && <p className="muted small">地図データの取得に失敗しました: {error}</p>}
      <div ref={mapEl} className="map" />
      <p className="small muted">数字の丸は近くのスポットのまとまりです。タップで拡大、ピンのタップで詳細へ。</p>
    </main>
  );
}
