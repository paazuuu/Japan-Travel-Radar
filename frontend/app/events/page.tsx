import type { Metadata } from "next";
import Link from "next/link";
import { EventCard } from "../../components/EventCard";
import { Empty } from "../../components/SpotCard";
import { api } from "../../lib/api";

export const metadata: Metadata = { title: "イベント・祭り", description: "関西で開かれる祭りや催しを、自治体の公開情報から集めています。" };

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
      <p className="note">
        自治体のオープンデータを自動で集めています。変更や中止の可能性があるため、お出かけ前に公式情報を確認してください。
      </p>
      {!!events?.length && <ul className="columns">{events.map((e) => <li key={e.id}><EventCard event={e} level="h2" /></li>)}</ul>}
      {events === null && <p className="muted">イベントを読み込めませんでした。時間をおいて再度お試しください。</p>}
      {events?.length === 0 && (
        <Empty kind="event" action={["/ranking", "おすすめの場所を見る"]}>いま登録されているイベントはありません。1日1回、新しい情報を集めています。</Empty>
      )}
    </main>
  );
}
