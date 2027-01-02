import type { RideItem, RideStop } from "./api";

export const LEVELS: Record<number, string> = { 1: "初級", 2: "中級", 3: "上級" };
export const SHAPES: Record<string, string> = { loop: "ひと回り", oneway: "片道", many: "コースの合計" };
export const PREFS: [code: string, name: string][] = [["25", "滋賀県"], ["26", "京都府"], ["27", "大阪府"], ["28", "兵庫県"], ["29", "奈良県"], ["30", "和歌山県"]];
export const prefNames = (codes: string[]) => PREFS.filter(([code]) => codes.includes(code)).map(([, name]) => name).join("・");

export function rideTime(hours?: number | null) {
  if (!hours) return null;
  const h = Math.floor(hours), m = Math.round(((hours - h) * 60) / 10) * 10;
  return `約${h ? `${h}時間` : ""}${m ? `${m}分` : ""}`;
}

/** Only the figures a page gives; what is not known is left out. */
export const rideFacts = (r: RideItem) =>
  [SHAPES[r.shape], r.climb_m != null && `登り ${r.climb_m.toLocaleString()}m`, rideTime(r.hours), LEVELS[r.level]].filter(Boolean).join("　");

/** (lat, lng) pairs of an encoded polyline. */
export function decodeLine(line: string): [number, number][] {
  const out: [number, number][] = [];
  const at = [0, 0];
  for (let i = 0; i < line.length;) {
    for (const axis of [0, 1]) {
      let value = 0, shift = 0, bits;
      do {
        bits = line.charCodeAt(i++) - 63;
        value |= (bits & 31) << shift;
        shift += 5;
      } while (bits >= 32);
      at[axis] += value & 1 ? ~(value >> 1) : value >> 1;
    }
    out.push([at[0] / 1e5, at[1] / 1e5]);
  }
  return out;
}

/** The stops in order as bicycle directions; the map app takes nine between start and end. */
export function bikeDirections(stops: RideStop[], loop: boolean) {
  const at = stops.filter((s) => s.lat != null && s.lng != null).map((s) => `${s.lat},${s.lng}`);
  if (at.length < 2) return null;
  const end = loop ? at[0] : at[at.length - 1];
  const between = at.slice(1, loop ? undefined : -1).filter((p) => p !== end).slice(0, 9);
  const query = new URLSearchParams({ api: "1", origin: at[0], destination: end, travelmode: "bicycling" });
  if (between.length) query.set("waypoints", between.join("|"));
  return `https://www.google.com/maps/dir/?${query}`;
}
