import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { Empty } from "../../components/Place";
import { api } from "../../lib/api";
import { LEVELS, PREFS, prefNames, rideFacts } from "../../lib/rides";

export const metadata: Metadata = {
  title: "自転車で旅する", description: "琵琶湖一周、淡路島一周、紀の川、飛鳥など、関西のサイクリングコース。地図、距離、登り、道中の見どころを載せています。",
};

type Props = { searchParams: Promise<{ prefecture?: string | string[]; level?: string | string[] }> };

export default async function RidesPage({ searchParams }: Props) {
  await connection();
  const [data, { prefecture, level }] = await Promise.all([api.rides(), searchParams]);
  const all = data?.rides ?? [];
  const rides = all.filter((r) => (!prefecture || r.prefs.includes(String(prefecture))) && (!level || String(r.level) === level));
  const link = (change: { prefecture?: string; level?: string }) => {
    const query = new URLSearchParams(Object.entries({ prefecture, level, ...change }).filter((e): e is [string, string] => typeof e[1] === "string" && !!e[1]));
    return `/rides${query.size ? `?${query}` : ""}`;
  };
  return (
    <main>
      <h1>自転車で旅する</h1>
      <p>国や府県が案内しているコースです。どこを通るか、距離、登り、途中で寄る所をまとめました。</p>
      {!!data?.views.length && (
        <p><Link className="link-inline tap" href="/rides/views">自転車でこそ行きたい景色 {data.views.length}か所</Link></p>
      )}
      {all.length > 0 && (
        <>
          <nav className="themes" aria-label="府県で絞り込む">
            <Link className="link-inline tap" href={link({ prefecture: "" })} aria-current={prefecture ? undefined : "page"}>すべて</Link>
            {PREFS.map(([code, name]) => <Link key={code} className="link-inline tap" href={link({ prefecture: code })} aria-current={prefecture === code ? "page" : undefined}>{name}</Link>)}
          </nav>
          <nav className="themes" aria-label="むずかしさで絞り込む">
            <Link className="link-inline tap" href={link({ level: "" })} aria-current={level ? undefined : "page"}>どのむずかしさも</Link>
            {Object.entries(LEVELS).map(([n, name]) => <Link key={n} className="link-inline tap" href={link({ level: n })} aria-current={level === n ? "page" : undefined}>{name}</Link>)}
          </nav>
        </>
      )}
      {rides.length > 0
        ? <ul className="list">{rides.map((r) => (
            <li key={r.id}>
              <Link href={`/rides/${r.id}`} className="guide-row">
                <h2 className="name">{r.name}</h2><span className="place-facts"><b>{r.km}km</b></span>
                <p className="place-meta">{[prefNames(r.prefs), rideFacts(r)].join("　")}</p>
                <p className="place-text">{r.about}</p>
              </Link>
            </li>
          ))}</ul>
        : all.length
          ? <Empty action={["/rides", "すべて見る"]}>この条件のコースはありません。</Empty>
          : <Empty action={["/guides", "体験・見どころを見る"]}>{data ? "コースの情報を集めているところです。" : "読み込めませんでした。時間をおいて再度お試しください。"}</Empty>}
      {rides.length > 0 && <p className="credit">初級・中級・上級は、距離と登りからこのサイトで分けた目安です。</p>}
    </main>
  );
}
