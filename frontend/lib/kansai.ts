import data from "./kansai-map.json";
import type { Point } from "./geo";

/** Outlines from 国土地理院「地球地図日本」, in the units of public/map/kansai.svg (scripts/build-map.mjs). */
interface Area { key: string; box: number[]; rings: number[][]; }
const AREAS = data as Record<string, Area>;
export const MAP = { width: 774, height: 1000 };

export function project({ lat, lng }: Point): { x: number; y: number } {
  return { x: (lng - 134.1) * Math.cos((34.6 * Math.PI) / 180) * 400, y: (35.85 - lat) * 400 };
}
export const onMap = (p: { x: number; y: number }) => p.x >= 0 && p.y >= 0 && p.x <= MAP.width && p.y <= MAP.height;

function inside(ring: number[], x: number, y: number): boolean {
  let odd = false;
  for (let i = 0, j = ring.length - 2; i < ring.length; j = i, i += 2) {
    const [xi, yi, xj, yj] = [ring[i], ring[i + 1], ring[j], ring[j + 1]];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) odd = !odd;
  }
  return odd;
}

/** The prefecture a position lies in, or null outside the six of Kansai. */
export function prefectureAt(at: Point): string | null {
  const { x, y } = project(at);
  return Object.keys(AREAS).find((name) => AREAS[name].rings.reduce((n, r) => n + Number(inside(r, x, y)), 0) % 2) ?? null;
}

/** File and position (in %) for drawing a place inside the outline of its prefecture. */
export function locate(at: Point, prefecture: string): { src: string; left: number; top: number } | null {
  const area = AREAS[prefecture];
  if (!area) return null;
  const { x, y } = project(at), [x0, y0, size] = area.box;
  return { src: outline(prefecture)!, left: ((x - x0) / size) * 100, top: ((y - y0) / size) * 100 };
}
export const outline = (prefecture: string) => (AREAS[prefecture] ? `/map/${AREAS[prefecture].key}.svg` : null);
