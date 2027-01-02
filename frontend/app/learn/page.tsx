import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { Empty } from "../../components/Place";
import { api, type LessonListItem } from "../../lib/api";

export const metadata: Metadata = {
  title: "勉強になる場所", description: "関西の寺や城、古墳、博物館、自然を、歴史の時代、学校で習う内容、世界遺産、興味から探せます。その場所の意味とよさも書いています。",
};

type Props = { searchParams: Promise<{ unit?: string | string[]; who?: string | string[]; heritage?: string | string[] }> };

/** The choices that occur, in the order of the file the texts come from. */
function choices<T extends { id: string }>(places: LessonListItem[], of: (p: LessonListItem) => T[], order: string[]): T[] {
  const all = new Map(places.flatMap(of).map((c) => [c.id, c]));
  return order.flatMap((id) => all.get(id) ?? []);
}
const ERAS = ["yayoi", "kofun", "asuka", "nara", "heian", "bushi", "muromachi", "sengoku", "edo", "chonin", "meiji", "kindai", "sengo"];
const TOPICS = ["chiso", "hoshi", "bosai", "sangyo", "craft", "kyodo", "sekai", "chiri"];
const READERS = ["kids", "history", "build", "art", "world", "science", "craft", "life"];

export default async function LearnPage({ searchParams }: Props) {
  await connection();
  const [data, query] = await Promise.all([api.lessons(), searchParams]);
  const all = data ?? [];
  const [unit, who, heritage] = [query.unit, query.who, query.heritage].map((v) => (typeof v === "string" ? v : ""));
  const places = all.filter((p) => (!unit || p.units.some((u) => u.id === unit)) && (!who || p.who.some((w) => w.id === who)) && (!heritage || p.heritage));
  const link = (change: { unit?: string; who?: string; heritage?: string }) => {
    const next = new URLSearchParams(Object.entries({ unit, who, heritage, ...change }).filter(([, v]) => v));
    return `/learn${next.size ? `?${next}` : ""}`;
  };
  const chosen = all.flatMap((p) => p.units).find((u) => u.id === unit);
  const row = (label: string, key: "unit" | "who", now: string, items: { id: string; label: string }[]) => (
    <>
      <h2 className="filter-title" id={`by-${label}`}>{label}</h2>
      <nav className="themes" aria-labelledby={`by-${label}`}>
        {items.map((c) => <Link key={c.id} className="link-inline tap" href={link({ [key]: now === c.id ? "" : c.id })} aria-current={now === c.id ? "page" : undefined}>{c.label}</Link>)}
      </nav>
    </>
  );
  return (
    <main>
      <h1>勉強になる場所</h1>
      <p>その場所が歴史や世界の中でどんな意味を持つか、どこがよいかを書いた{all.length || ""}か所です。</p>
      {all.length > 0 && (
        <details open={!(unit || who || heritage)}>
          <summary className="link-inline tap">時代や興味から選ぶ</summary>
          {row("時代", "unit", unit, choices(all, (p) => p.units, ERAS))}
          {row("学ぶこと", "unit", unit, choices(all, (p) => p.units, TOPICS))}
          {row("興味", "who", who, choices(all, (p) => p.who, READERS))}
          <h2 className="filter-title" id="by-heritage">世界遺産</h2>
          <nav className="themes" aria-labelledby="by-heritage">
            <Link className="link-inline tap" href={link({ heritage: heritage ? "" : "1" })} aria-current={heritage ? "page" : undefined}>世界遺産だけ</Link>
          </nav>
        </details>
      )}
      {chosen && <p>{chosen.label}は、{chosen.grade}で「{chosen.text}」を学びます（<a className="link-inline" href={chosen.url} target="_blank" rel="noreferrer">学習指導要領</a>）。</p>}
      {places.length > 0
        ? <>
            <p role="status">
              {[chosen?.label, all.flatMap((p) => p.who).find((w) => w.id === who)?.label, heritage && "世界遺産"].filter(Boolean).join("、") || "すべて"} {places.length}か所
              {(unit || who || heritage) && <>　<Link className="link-inline tap" href="/learn">条件を外す</Link></>}
            </p>
            <ul className="list">{places.map((p) => (
              <li key={p.id}>
                <Link href={`/spots/${p.id}`} className="guide-row">
                  <h3 className="name">{p.name}</h3><span className="place-facts">{p.heritage && "世界遺産"}</span>
                  <p className="place-meta">{[p.prefecture, p.units.map((u) => u.label).join("・")].filter(Boolean).join("　")}</p>
                  <p className="place-text">{p.charm}。</p>
                </Link>
              </li>
            ))}</ul>
          </>
        : all.length
          ? <Empty action={["/learn", "すべて見る"]}>この条件の場所はありません。</Empty>
          : <Empty action={["/guides", "体験・見どころを見る"]}>{data ? "場所の情報を集めているところです。" : "読み込めませんでした。時間をおいて再度お試しください。"}</Empty>}
      {places.length > 0 && <p className="credit">文章は、公式のページと広く知られた歴史をもとにAIがまとめました。「よさ」はこのサイトの考えです。</p>}
    </main>
  );
}
