import Link from "next/link";
import { EventCard } from "../../components/EventCard";
import { api } from "../../lib/api";

export default async function EventsPage({
  searchParams,
}: {
  searchParams: Promise<{ all?: string }>;
}) {
  const all = (await searchParams).all === "true";
  const events = await api.events(`${all ? "" : "upcoming=true&"}limit=200`);

  return (
    <main>
      <h1>イベント・祭り</h1>
      <div className="tabs">
        <Link href="/events" className={all ? "" : "active"}>開催中・これから</Link>
        <Link href="/events?all=true" className={all ? "active" : ""}>終了分も含む</Link>
      </div>
      <p className="small muted">
        自治体のオープンデータを自動で集めています。変更や中止の可能性があるため、お出かけ前に公式情報を確認してください。
      </p>
      <div className="grid">
        {(events ?? []).map((e) => <EventCard key={e.id} event={e} />)}
      </div>
      {events === null && <p className="muted">イベントを読み込めませんでした。時間をおいて再度お試しください。</p>}
      {events?.length === 0 && (
        <p className="muted">いま登録されているイベントはありません。<code>./scripts/collect.sh</code> で収集できます。</p>
      )}
    </main>
  );
}
