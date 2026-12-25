import type { EventItem } from "../lib/api";
import { Thumb } from "./SpotCard";

const KINDS: Record<string, [emoji: string, label: string]> = {
  festival: ["🎆", "祭り・季節行事"],
  illumination: ["✨", "イルミネーション"],
  market: ["🛍", "マルシェ・市"],
  music: ["🎵", "音楽・舞台"],
  exhibition: ["🖼", "展示"],
  nature: ["🌿", "自然"],
  sports: ["🏃", "スポーツ"],
  other: ["📍", "その他"],
};

const day = new Intl.DateTimeFormat("ja-JP", {
  year: "numeric", month: "numeric", day: "numeric", weekday: "short", timeZone: "UTC",
});
const format = (iso: string) => day.format(new Date(`${iso}T00:00:00Z`));

export function period({ start_at, end_at }: EventItem): string {
  if (!start_at) return "日程未定";
  return end_at && end_at !== start_at ? `${format(start_at)} 〜 ${format(end_at)}` : format(start_at);
}

export function EventCard({ event: e }: { event: EventItem }) {
  const [emoji, label] = KINDS[e.subcategory ?? ""] ?? KINDS.other;
  const place = [e.prefecture, e.venue].filter(Boolean).join(" · ");
  return (
    <article className="card">
      <Thumb src={e.image_url} alt={e.name} emoji={emoji} />
      <div className="title clamp-2">{e.name}</div>
      <div className="meta">📅 {period(e)}{e.time_text ? ` ${e.time_text}` : ""}</div>
      {place && <div className="meta">📍 {place}</div>}
      {e.price_text && <div className="meta clamp-2">💴 {e.price_text}</div>}
      {e.description && <div className="small muted clamp-3">{e.description}</div>}
      <div className="tagrow">
        <span className="badge">{label}</span>
        {e.official_url && (
          <a className="badge official" href={e.official_url} target="_blank" rel="noreferrer">公式</a>
        )}
      </div>
      {/* Open licences such as CC BY ask for this credit. */}
      {e.source_url && e.license_note && (
        <a className="credit" href={e.source_url} target="_blank" rel="noreferrer">出典: {e.license_note}</a>
      )}
    </article>
  );
}
