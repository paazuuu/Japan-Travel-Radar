import Link from "next/link";
import type { Point } from "../lib/geo";
import { MAP, locate, onMap, prefectureAt, project } from "../lib/kansai";

interface Mark extends Point { id: string; name: string; }

/** Where in its prefecture a place lies: the outline with one dot. */
export function Locator({ lat, lng, prefecture }: { lat?: number | null; lng?: number | null; prefecture?: string | null }) {
  if (lat == null || lng == null) return null;
  const name = prefecture ?? prefectureAt({ lat, lng });
  const at = name ? locate({ lat, lng }, name) : null;
  if (!at) return null;
  return (
    <span className="locator">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={at.src} alt="" width={120} height={120} decoding="async" />
      <i style={{ left: `${at.left.toFixed(1)}%`, top: `${at.top.toFixed(1)}%` }} />
    </span>
  );
}

/** Moves numbers that would cover each other apart; a thin line still leads to the true place. */
function spread(points: { x: number; y: number }[], gap: number) {
  const at = points.map((p) => ({ ...p }));
  for (let round = 0; round < 60; round++) {
    let moved = false;
    for (let i = 0; i < at.length; i++) for (let j = i + 1; j < at.length; j++) {
      const dx = at[j].x - at[i].x || 0.1 * (j - i), dy = at[j].y - at[i].y || 0.1;
      const far = Math.hypot(dx, dy);
      if (far >= gap) continue;
      const push = (gap - far) / 2 / far;
      at[i].x -= dx * push; at[i].y -= dy * push; at[j].x += dx * push; at[j].y += dy * push;
      moved = true;
    }
    if (!moved) break;
  }
  return at;
}

function Numbers({ marks, unit, first = 1 }: { marks: { x: number; y: number }[]; unit: number; first?: number }) {
  const at = spread(marks, unit * 2.3);
  return (
    <>
      {marks.map((m, i) => (
        <g key={i}>
          <line x1={m.x} y1={m.y} x2={at[i].x} y2={at[i].y} stroke="#161616" strokeWidth={unit * 0.14} />
          <circle cx={m.x} cy={m.y} r={unit * 0.22} fill="#161616" />
        </g>
      ))}
      {at.map((p, i) => (
        <g key={i}>
          <circle cx={p.x} cy={p.y} r={unit} fill="#161616" stroke="#fff" strokeWidth={unit * 0.16} />
          <text x={p.x} y={p.y + unit * 0.42} fontSize={unit * 1.2} fontWeight={700} textAnchor="middle" fill="#fff">{first + i}</text>
        </g>
      ))}
    </>
  );
}

const LABELS: Record<string, [x: number, y: number]> = {
  兵庫県: [24, 29], 京都府: [57, 20.5], 滋賀県: [87.5, 33], 大阪府: [46, 56], 奈良県: [77, 62], 和歌山県: [62, 82],
};

/** All collected places as dots, the best-placed ones as numbers. */
export function KansaiMap({ spots, marks, prefectures }: {
  spots: Point[]; marks: Mark[]; prefectures: { value: string; label: string; count: number }[];
}) {
  // One dot per spot of the drawing is enough; it also keeps the page small.
  const dots = [...new Set(spots.map(project).filter(onMap).map((p) => `M${Math.round(p.x)} ${Math.round(p.y)}h0`))].join("");
  return (
    <figure className="kansai">
      <svg viewBox={`0 0 ${MAP.width} ${MAP.height}`} role="img" aria-label={`関西の地図。${marks.map((m, i) => `${i + 1} ${m.name}`).join("、")}の場所`}>
        <image href="/map/kansai.svg" width={MAP.width} height={MAP.height} />
        <path d={dots} stroke="#fff" strokeWidth={4.5} strokeLinecap="round" />
        <Numbers marks={marks.map(project)} unit={25} />
      </svg>
      {prefectures.filter((p) => LABELS[p.label]).map((p) => (
        <Link key={p.value} href={`/ranking?prefecture=${p.value}`} className="kansai-label"
          style={{ left: `${LABELS[p.label][0]}%`, top: `${LABELS[p.label][1]}%` }}>
          <span>{p.label.slice(0, -1)} <b>{p.count.toLocaleString()}</b></span>
        </Link>
      ))}
    </figure>
  );
}

/** Part of the map around some places: numbered stops joined by a line, or a single dot. */
export function RouteMap({ stops, from, label }: { stops: Point[]; from?: Point | null; label: string }) {
  const points = stops.map(project), start = from ? project(from) : null;
  const all = start ? [start, ...points] : points;
  if (!all.length || !all.every(onMap)) return null;
  const xs = all.map((p) => p.x), ys = all.map((p) => p.y);
  const [cx, cy] = [(Math.min(...xs) + Math.max(...xs)) / 2, (Math.min(...ys) + Math.max(...ys)) / 2];
  // At least some 45 km across, so that a coast or a border shows where this is.
  const height = Math.max(165, (Math.max(...ys) - Math.min(...ys)) * 1.45, (Math.max(...xs) - Math.min(...xs)) * 1.15);
  const width = height * 1.25;
  const unit = height / 24;
  return (
    <svg className="route-map" viewBox={`${(cx - width / 2).toFixed(1)} ${(cy - height / 2).toFixed(1)} ${width.toFixed(1)} ${height.toFixed(1)}`} role="img" aria-label={label}>
      <image href="/map/kansai.svg" width={MAP.width} height={MAP.height} />
      {all.length > 1 && <path d={"M" + all.map((p) => `${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join("L") + (start ? "Z" : "")} fill="none" stroke="#161616" strokeWidth={unit * 0.3} strokeLinejoin="round" />}
      {start && <rect x={start.x - unit * 0.7} y={start.y - unit * 0.7} width={unit * 1.4} height={unit * 1.4} fill="#fff" stroke="#161616" strokeWidth={unit * 0.3} />}
      {points.length === 1 && !start
        ? <circle cx={points[0].x} cy={points[0].y} r={unit * 0.75} fill="#161616" stroke="#fff" strokeWidth={unit * 0.35} />
        : <Numbers marks={points} unit={unit} />}
    </svg>
  );
}
