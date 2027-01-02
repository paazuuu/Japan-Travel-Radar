"use client";

import "leaflet/dist/leaflet.css";
import type { Map as LeafletMap } from "leaflet";
import { useEffect, useRef, useState } from "react";
import { decodeLine } from "../lib/rides";

export interface RideMark { lat: number; lng: number; label: string; name: string; text?: string | null; }

/** A map of the line that is known and numbered stops; the same numbers stand in the list below it. */
export default function RideMap({ line, marks, name }: { line?: string | null; marks: RideMark[]; name: string }) {
  const el = useRef<HTMLDivElement>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let map: LeafletMap | null = null;
    let gone = false;
    import("leaflet").then(({ default: L }) => {
      if (gone || !el.current) return;
      map = L.map(el.current, { scrollWheelZoom: false });
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors', maxZoom: 18,
      }).addTo(map);
      const path = line ? decodeLine(line) : [];
      if (path.length) {
        L.polyline(path, { color: "#fff", weight: 9, opacity: 0.9, interactive: false }).addTo(map);
        L.polyline(path, { color: "#00539b", weight: 5, interactive: false }).addTo(map);
      }
      for (const m of marks) {
        const box = document.createElement("div");      // text from nodes, never an HTML string
        const title = document.createElement("b");
        title.textContent = m.name;
        box.append(title);
        if (m.text) {
          const text = document.createElement("div");
          text.textContent = m.text;
          box.append(text);
        }
        const number = document.createElement("span");
        number.textContent = m.label;
        L.marker([m.lat, m.lng], { icon: L.divIcon({ className: "ride-stop", html: number, iconSize: [30, 30] }), title: m.name, alt: `${m.label} ${m.name}` })
          .bindPopup(box).addTo(map);
      }
      const all: [number, number][] = [...path, ...marks.map((m): [number, number] => [m.lat, m.lng])];
      if (all.length) map.fitBounds(L.latLngBounds(all), { padding: [30, 30], maxZoom: 13, animate: false });
    }).catch(() => setFailed(true));
    return () => {
      gone = true;
      map?.remove();
    };
  }, [line, marks]);
  if (failed) return <p>地図を読み込めませんでした。時間をおいて再度お試しください。</p>;
  return <div ref={el} className="map ride-map" role="region" aria-label={`${name}の地図`} />;
}
