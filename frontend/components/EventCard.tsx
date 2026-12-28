import { CalendarDays, Clock, MapPin, Ticket } from "lucide-react";
import type { EventItem } from "../lib/api";
import { EVENT_KINDS } from "../lib/eventKinds";

const day = new Intl.DateTimeFormat("ja-JP", { month: "numeric", day: "numeric", weekday: "short", timeZone: "UTC" });
const fullDay = new Intl.DateTimeFormat("ja-JP", { year: "numeric", month: "numeric", day: "numeric", weekday: "short", timeZone: "UTC" });
const utc = (iso: string) => new Date(`${iso}T00:00:00Z`);

export function period({ start_at, end_at }: EventItem): string {
  if (!start_at) return "日程未定";
  const sameYear = !end_at || start_at.slice(0, 4) === end_at.slice(0, 4);
  return end_at && end_at !== start_at ? `${fullDay.format(utc(start_at))} 〜 ${(sameYear ? day : fullDay).format(utc(end_at))}` : fullDay.format(utc(start_at));
}

/** The day it starts, or 開催中 once it has. */
function DateBlock({ event }: { event: EventItem }) {
  const today = new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Tokyo" }).format(new Date());
  if (!event.start_at) return <div className="event-date"><span>日程</span><small>未定</small></div>;
  const running = event.start_at < today && (event.end_at ?? event.start_at) >= today;
  const [, month, date] = (running && event.end_at ? event.end_at : event.start_at).split("-").map(Number);
  const weekday = new Intl.DateTimeFormat("ja-JP", { weekday: "short", timeZone: "UTC" }).format(utc(running && event.end_at ? event.end_at : event.start_at));
  return (
    <div className="event-date" aria-hidden="true">
      <span>{running ? "開催中" : `${month}月`}</span><b>{running ? `${month}/${date}` : date}</b><small>{running ? "まで" : weekday}</small>
    </div>
  );
}

export function EventCard({ event: e, level: Name = "h3" }: { event: EventItem; level?: "h2" | "h3" }) {
  const [, label] = EVENT_KINDS[e.subcategory ?? ""] ?? EVENT_KINDS.other;
  const place = [e.prefecture, e.venue].filter(Boolean).join(" ");
  return (
    <article className="event">
      <DateBlock event={e} />
      <div>
        <Name className="name">{e.name}</Name>
        <div className="facts-line">
          <span className="with-icon"><CalendarDays size={15} />{period(e)}</span>
          {e.time_text && <span className="with-icon"><Clock size={15} />{e.time_text}</span>}
          {place && <span className="with-icon"><MapPin size={15} />{place}</span>}
          {e.price_text && <span className="with-icon"><Ticket size={15} />{e.price_text}</span>}
        </div>
        {e.description && <p className="place-text clamp-3">{e.description}</p>}
        <div className="tagrow" style={{ marginTop: "0.5rem" }}>
          <span className="badge">{label}</span>
          {e.official_url && <a className="link-inline tap" href={e.official_url} target="_blank" rel="noreferrer">公式サイト</a>}
        </div>
        {/* Open licences such as CC BY ask for this credit. */}
        {e.source_url && e.license_note && (
          <a className="credit" href={e.source_url} target="_blank" rel="noreferrer">出典: {e.license_note}</a>
        )}
      </div>
    </article>
  );
}
