import type { Metadata } from "next";
import Link from "next/link";
import { EventList } from "../../components/EventList";
import { Empty } from "../../components/Place";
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
        自治体が公開している情報です。変更や中止もあるので、お出かけ前に公式サイトを確認してください。
      </p>
      {!!events?.length && <EventList events={events} level="h2" />}
      {events === null && <p className="muted">イベントを読み込めませんでした。時間をおいて再度お試しください。</p>}
      {events?.length === 0 && (
        <Empty action={["/ranking", "おすすめの場所を見る"]}>いま登録されているイベントはありません。1日1回、新しい情報を集めています。</Empty>
      )}
    </main>
  );
}
