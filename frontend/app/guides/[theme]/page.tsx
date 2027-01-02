import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Empty, placeKind } from "../../../components/Place";
import { api, priceRange, type GuideListItem } from "../../../lib/api";
import { GUIDES } from "../../../lib/guides";

type Props = { params: Promise<{ theme: string }>; searchParams: Promise<{ prefecture?: string | string[] }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { theme } = await params;
  const guide = GUIDES.find((g) => g.theme === theme);
  return guide ? { title: guide.title, description: guide.about } : { robots: { index: false } };
}

function Row({ place: p, level: Name }: { place: GuideListItem; level: "h2" | "h3" }) {
  const price = priceRange(p.estimated_budget_min, p.estimated_budget_max);
  return (
    <Link href={`/spots/${p.id}`} className="guide-row">
      <Name className="name">{p.name}</Name>
      {price && <span className="place-facts"><b>{price}</b></span>}
      <p className="place-meta">{[p.prefecture, placeKind(p)].filter(Boolean).join("　")}</p>
      <p className="place-text">{p.lead}</p>
    </Link>
  );
}

export default async function GuideThemePage({ params, searchParams }: Props) {
  const [{ theme }, { prefecture }] = await Promise.all([params, searchParams]);
  const guide = GUIDES.find((g) => g.theme === theme);
  if (!guide) notFound();
  const all = await api.guides(theme);
  const prefectures = [...new Map((all ?? []).map((p) => [p.prefecture_code, p.prefecture]))].filter(([code]) => code);
  const places = (all ?? []).filter((p) => !prefecture || p.prefecture_code === prefecture);
  const groups = guide.topics.map(([topic, label]) => ({ topic, label, places: places.filter((p) => p.topics.includes(topic)) })).filter((g) => g.places.length);

  return (
    <main>
      <h1>{guide.title}</h1>
      <p>{guide.about}</p>
      {prefectures.length > 1 && (
        <nav className="themes" aria-label="府県で絞り込む">
          <Link className="link-inline tap" href={`/guides/${theme}`} aria-current={prefecture ? undefined : "page"}>すべて</Link>
          {prefectures.map(([code, name]) => (
            <Link key={code} className="link-inline tap" href={`/guides/${theme}?prefecture=${code}`} aria-current={prefecture === code ? "page" : undefined}>{name}</Link>
          ))}
        </nav>
      )}
      {groups.length > 1 && (
        <nav className="themes" aria-label="このページの中">
          {groups.map((g) => <a key={g.topic} className="link-inline tap" href={`#${g.topic.split(":")[1]}`}>{g.label} {g.places.length}</a>)}
        </nav>
      )}
      {guide.note && <p className="note">{guide.note}</p>}
      {guide.topics.length
        ? groups.map((g) => (
            <section key={g.topic} id={g.topic.split(":")[1]}>
              <h2>{g.label}</h2>
              <ul className="list two">{g.places.map((p) => <li key={p.id}><Row place={p} level="h3" /></li>)}</ul>
            </section>
          ))
        : <ul className="list two">{places.map((p) => <li key={p.id}><Row place={p} level="h2" /></li>)}</ul>}
      {places.length === 0 && (all?.length
        ? <Empty action={[`/guides/${theme}`, "すべて見る"]}>この府県にはまだありません。</Empty>
        : <Empty action={["/guides", "ほかのテーマを見る"]}>{all ? "場所の情報を集めているところです。" : "読み込めませんでした。時間をおいて再度お試しください。"}</Empty>)}
    </main>
  );
}
