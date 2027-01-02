import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { Empty } from "../../../components/Place";
import RideMap from "../../../components/RideMap";
import { api } from "../../../lib/api";
import { prefNames } from "../../../lib/rides";

export const metadata: Metadata = {
  title: "自転車でこそ行きたい景色", description: "車が入れない道、駅から遠い海岸や峠、止まる場所のない湖ぞいの道。関西で、自転車だから楽しめる景色を集めました。",
};

const KINDS: [kind: string, title: string, about: string][] = [
  ["carfree", "車が入れない道", "自転車と歩く人だけが通れます。"],
  ["far", "駅から遠い所", "電車では行きにくく、走って行くかいのある所です。車でも行けます。"],
  ["stop", "好きな所で止まれる道", "車では止まりにくい道です。"],
];

export default async function RideViewsPage() {
  await connection();
  const data = await api.rides();
  const names = new Map(data?.rides.map((r) => [r.id, r.name]));
  const groups = KINDS.map(([kind, title, about]) => ({ kind, title, about, views: (data?.views ?? []).filter((v) => v.kind === kind) })).filter((g) => g.views.length);
  const order = groups.flatMap((g) => g.views);
  const marks = order.flatMap((v, i) => (v.lat != null && v.lng != null ? [{ lat: v.lat, lng: v.lng, label: String(i + 1), name: v.name, text: v.why }] : []));
  return (
    <main>
      <p><Link className="link-inline tap" href="/rides">自転車のコース一覧</Link></p>
      <h1>自転車でこそ行きたい景色</h1>
      <p>自転車がよい理由ごとに分けました。通るコースも書いています。</p>
      {order.length === 0
        ? <Empty action={["/rides", "コースを見る"]}>{data ? "景色の情報を集めているところです。" : "読み込めませんでした。時間をおいて再度お試しください。"}</Empty>
        : <RideMap marks={marks} name="景色" />}
      {groups.map((g) => (
        <section key={g.kind}>
          <h2>{g.title}</h2>
          <p>{g.about}</p>
          <ul className="ride-stops">
            {g.views.map((v) => (
              <li key={v.name}>
                <b className="n">{order.indexOf(v) + 1}</b>
                <div>
                  <h3 className="name">{v.name}</h3>
                  <p className="place-meta">{[prefNames([v.pref]), v.station_km != null && v.station_km >= 1 && `${v.station}駅から直線で${v.station_km}km`].filter(Boolean).join("　")}</p>
                  <p className="place-text">{v.text}。</p>
                  <p className="place-text">{v.why}。</p>
                  {v.care && <p className="place-text">注意: {v.care}。</p>}
                  <p className="facts-line">
                    {v.rides.map((id) => names.has(id) && <Link key={id} className="link-inline tap" href={`/rides/${id}`}>{names.get(id)}</Link>)}
                    <a className="link-inline tap" href={v.page} target="_blank" rel="noreferrer">{v.label}のページ</a>
                    {!v.opened && <span>ページは開けず、検索の結果で確認</span>}
                  </p>
                </div>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </main>
  );
}
