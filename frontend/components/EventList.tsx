import type { EventItem } from "../lib/api";
import { EVENT_KINDS } from "../lib/eventKinds";

const day = new Intl.DateTimeFormat("ja-JP", { month: "numeric", day: "numeric", weekday: "short", timeZone: "UTC" });
const fullDay = new Intl.DateTimeFormat("ja-JP", { year: "numeric", month: "numeric", day: "numeric", weekday: "short", timeZone: "UTC" });
const utc = (iso: string) => new Date(`${iso}T00:00:00Z`);

function period({ start_at, end_at }: EventItem): string {
  if (!start_at) return "日程未定";
  const sameYear = !end_at || start_at.slice(0, 4) === end_at.slice(0, 4);
  return end_at && end_at !== start_at ? `${fullDay.format(utc(start_at))} 〜 ${(sameYear ? day : fullDay).format(utc(end_at))}` : fullDay.format(utc(start_at));
}

/** The day it starts, or the last day once it is running. */
function DateBlock({ event: e }: { event: EventItem }) {
  const today = new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Tokyo" }).format(new Date());
  if (!e.start_at) return <div className="event-date"><small>日程未定</small></div>;
  const running = e.start_at < today && (e.end_at ?? e.start_at) >= today;
  const date = running && e.end_at ? e.end_at : e.start_at;
  const [, month, dayOfMonth] = date.split("-").map(Number);
  const weekday = new Intl.DateTimeFormat("ja-JP", { weekday: "short", timeZone: "UTC" }).format(utc(date));
  return <div className="event-date" aria-hidden="true"><b>{month}/{dayOfMonth}</b><small>{running ? "まで" : weekday}</small></div>;
}

function EventRow({ event: e, level: Name }: { event: EventItem; level: "h2" | "h3" }) {
  const label = EVENT_KINDS[e.subcategory ?? ""] ?? EVENT_KINDS.other;
  const several = e.end_at && e.end_at !== e.start_at;
  return (
    <article className="event">
      <DateBlock event={e} />
      <div>
        <Name className="name">{e.name}</Name>
        <p className="place-meta">{[label, e.prefecture, e.venue].filter(Boolean).join("　")}</p>
        <p className="place-facts">
          <span className={several || !e.start_at ? undefined : "visually-hidden"}>{period(e)}</span>
          {e.time_text && <span>{e.time_text}</span>}
          {e.price_text && <b>{e.price_text}</b>}
        </p>
        {e.description && <p className="place-text clamp-3">{e.description}</p>}
        {e.official_url && <a className="link-inline tap" href={e.official_url} target="_blank" rel="noreferrer">公式サイト</a>}
      </div>
    </article>
  );
}

/** Events, with the credit that open licences such as CC BY ask for given once per source. */
export function EventList({ events, level = "h3" }: { events: EventItem[]; level?: "h2" | "h3" }) {
  const credits = new Map(events.filter((e) => e.source_url && e.license_note).map((e) => [e.license_note!, e.source_url!]));
  return (
    <>
      <ul className="list two">{events.map((e) => <li key={e.id}><EventRow event={e} level={level} /></li>)}</ul>
      {credits.size > 0 && (
        <p className="credit">
          出典: {[...credits].map(([note, url], i) => <span key={note}>{i > 0 && "、"}<a className="link-inline" href={url} target="_blank" rel="noreferrer">{note}</a></span>)}
        </p>
      )}
    </>
  );
}
