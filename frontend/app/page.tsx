import Link from "next/link";
import { connection } from "next/server";
import { KansaiMap } from "../components/AreaMap";
import { EventList } from "../components/EventList";
import { Credits } from "../components/Credits";
import { FoodRow } from "../components/FoodRow";
import { DistanceList, PlaceRow, placeKind } from "../components/Place";
import { api, type RankingItem } from "../lib/api";
import { THEMES } from "../lib/categories";
import { outline } from "../lib/kansai";
import { kindOf } from "../lib/kinds";
import { GUIDES } from "../lib/guides";
import { currentSeason, seasonLabel } from "../lib/labels";

// Osaka (Umeda) as the default day-trip origin for MVP.
const OSAKA = { lat: 34.7025, lng: 135.4959 };

function Section({ title, children, href, more = "すべて見る" }: {
  title: string; children: React.ReactNode; href?: string; more?: string;
}) {
  return (
    <section>
      <div className="section-head">
        <h2>{title}</h2>
        {href && <Link className="link-inline tap" href={href} aria-label={`${title}: ${more}`}>{more}</Link>}
      </div>
      {children}
    </section>
  );
}

// Trips to start from; opening one makes the plan.
const TRIPS = [
  { label: "大阪から 絶景と魚料理、5,000円", query: { origin: "大阪", purpose: "絶景", food: "魚", budget: "5000", party_size: "1" } },
  { label: "京都から お寺めぐり、5,000円", query: { origin: "京都", purpose: "お寺", budget: "5000", party_size: "1" } },
];

/** On a new server the first collection and scoring take a while. */
function Pending() {
  return <p className="note">集計中です。スポットが集まってから数分で表示されます。</p>;
}

/** The season's places, prefecture by prefecture. */
function ByPrefecture({ items }: { items: RankingItem[] }) {
  const groups = new Map<string, RankingItem[]>();
  for (const it of items) if (it.prefecture) groups.set(it.prefecture, [...(groups.get(it.prefecture) ?? []), it]);
  return (
    <div className="areas">
      {[...groups].map(([name, list]) => (
        <div key={name} className="area">
          <div className="area-head">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            {outline(name) && <img src={outline(name)!} alt="" />}
            <h3 className="name">{name}</h3>
          </div>
          <ul>
            {list.map((it) => (
              <li key={it.id}><Link href={`/spots/${it.id}`}><span>{it.name}</span><span className="place-meta">{placeKind(it)}</span></Link></li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  );
}

export default async function Home() {
  await connection(); // render per request: the backend is not running at build time
  const [rising, trending, seasonal, dayTrip, events, restaurants, facets, pins, guideThemes] = await Promise.all([
    api.rankings("rising", {}, 20),
    api.rankings("trending"),
    api.rankings("seasonal", {}, 100),
    api.popularNear(OSAKA.lat, OSAKA.lng, 60000, 60),
    api.events("upcoming=true&limit=4"),
    api.restaurants("limit=8"),
    api.facets(),
    api.pins(),
    api.guideThemes(),
  ]);
  const top = (trending ?? []).slice(0, 5);
  // A place that is near the top of several lists appears in the first of them only.
  const shown = new Set(top.map((it) => it.id));
  // And only so many of one group, so that winter is not hot springs alone.
  function pick<T extends { id: string }>(list: T[] | null, count: number, group: (it: T) => string, most: number): T[] {
    const seen: Record<string, number> = {};
    const picked = (list ?? []).filter((it) => {
      if (shown.has(it.id)) return false;
      const key = group(it);
      seen[key] = (seen[key] ?? 0) + 1;
      return seen[key] <= most;
    }).slice(0, count);
    picked.forEach((it) => shown.add(it.id));
    return picked;
  }
  const risingNow = pick(rising, 6, kindOf, 2);
  const nearOsaka = pick(dayTrip, 10, kindOf, 3).sort((a, b) => (a.distance_m ?? 0) - (b.distance_m ?? 0));
  // Two of a kind in each prefecture at most, then the best five of each.
  const varied = pick(seasonal, 100, (it) => `${it.prefecture} ${kindOf(it)}`, 2);
  const inSeason = varied.filter((it, i) => varied.slice(0, i).filter((o) => o.prefecture === it.prefecture).length < 5);
  const themes = (facets?.themes ?? []).filter((t) => t.count >= 3).slice(0, 8);

  return (
    <main>
      <div className="top">
        <div className="top-intro">
          <h1>関西の旅先{facets?.total ? ` ${facets.total.toLocaleString()}か所` : ""}</h1>
          <p>話題と季節の点数で、毎日並べ替えています。料金・営業時間・行き方も、分かるものは載せています。</p>
          <form action="/search" method="get" role="search" className="search-box">
            <input name="q" type="search" placeholder="場所、温泉、紅葉など" aria-label="スポットを検索" />
            <button type="submit" className="primary">検索</button>
          </form>
          {themes.length > 0 && (
            <p className="themes">
              {themes.map((t) => (
                <Link key={t.value} className="link-inline tap" href={`/ranking?theme=${encodeURIComponent(t.value)}`}>{THEMES[t.value] ?? t.label}</Link>
              ))}
            </p>
          )}
          <div className="trips">
            <h2>日帰りプランを作る</h2>
            <ul>
              {TRIPS.map(({ label, query }) => <li key={label}><Link className="link-inline tap" href={{ pathname: "/planner", query }}>{label}</Link></li>)}
              <li><Link className="link-inline tap" href="/planner">条件を自分で決める</Link></li>
            </ul>
          </div>
        </div>
        {pins && pins.length > 0 && (
          <KansaiMap spots={pins} prefectures={facets?.prefectures ?? []}
            marks={top.flatMap((it) => (it.lat != null && it.lng != null ? [{ id: it.id, name: it.name, lat: it.lat, lng: it.lng }] : []))} />
        )}
        <div className="top-list">
          <div className="section-head">
            <h2>いまの上位5か所</h2>
            <Link className="link-inline tap" href="/ranking">30位まで見る</Link>
          </div>
          {top.length
            ? <ol className="list">{top.map((it, i) => <li key={it.id}><PlaceRow place={it} rank={i + 1} /></li>)}</ol>
            : <Pending />}
        </div>
      </div>

      {!!guideThemes?.length && (
        <Section title="したいことから探す">
          <ul className="list two">
            {GUIDES.flatMap((g) => {
              const count = guideThemes.find((t) => t.value === g.theme)?.count;
              return count ? [(
                <li key={g.theme}>
                  <Link href={`/guides/${g.theme}`} className="guide-row">
                    <h3 className="name">{g.title}</h3><span className="place-facts"><b>{count}か所</b></span>
                    <p className="place-text">{g.about}</p>
                  </Link>
                </li>
              )] : [];
            })}
            <li key="learn">
              <Link href="/learn" className="guide-row">
                <h3 className="name">勉強になる場所</h3>
                <p className="place-text">歴史や世界の中での意味、学校で習う内容とのつながり、その場所のよさ。時代や興味から選べます。</p>
              </Link>
            </li>
            <li key="rides">
              <Link href="/rides" className="guide-row">
                <h3 className="name">自転車で旅する</h3>
                <p className="place-text">琵琶湖や淡路島の一周、川ぞい、峠ごえ。地図、距離、登り、道中の見どころと、自転車でこそ行きたい景色です。</p>
              </Link>
            </li>
          </ul>
        </Section>
      )}

      <Section title="急上昇" href="/ranking?kind=rising">
        {risingNow.length ? <ul className="list two">{risingNow.map((it) => <li key={it.id}><PlaceRow place={it} text /></li>)}</ul> : <Pending />}
      </Section>

      <Section title="大阪駅から日帰り" href="/planner" more="日帰りプランを作る">
        {nearOsaka.length ? <><DistanceList spots={nearOsaka} /><p className="credit">距離は大阪駅からの直線です。</p></> : <Pending />}
      </Section>

      <Section title={`${seasonLabel(currentSeason())}の行き先`} href="/ranking?kind=seasonal">
        {inSeason.length ? <ByPrefecture items={inSeason} /> : <Pending />}
      </Section>

      <Section title="これからのイベント" href="/events">
        {events?.length ? <EventList events={events} /> : <p>いま登録されている、これからのイベントはありません。</p>}
      </Section>

      {!!restaurants?.length && (
        <Section title="食べる" href="/food">
          <ul className="list two">{restaurants.map((r) => <li key={r.id}><FoodRow restaurant={r} /></li>)}</ul>
          <Credits of={restaurants} />
        </Section>
      )}
    </main>
  );
}
