import { ChevronRight, Search } from "lucide-react";
import Link from "next/link";
import { connection } from "next/server";
import { EventCard } from "../components/EventCard";
import { FoodRow } from "../components/FoodRow";
import { HeroArt } from "../components/Hero";
import { sceneKind, type SceneFacts } from "../components/Scene";
import { FeatureCard, RankingCard, RankingRow, SpotCard } from "../components/SpotCard";
import { api } from "../lib/api";
import { THEMES } from "../lib/categories";
import { currentSeason, seasonLabel } from "../lib/labels";

// Osaka (Umeda) as the default day-trip origin for MVP.
const OSAKA = { lat: 34.7025, lng: 135.4959 };

function Section({ title, children, href, more = "もっと見る" }: {
  title: string; children: React.ReactNode; href?: string; more?: string;
}) {
  return (
    <section>
      <div className="section-head">
        <h2>{title}</h2>
        {href && <Link className="more with-icon" href={href}>{more}<ChevronRight size={16} /></Link>}
      </div>
      {children}
    </section>
  );
}

/** On a new server the first collection and scoring take a while. */
function Pending() {
  return <p className="note">集計中です。スポットが集まってから数分で表示されます。</p>;
}

export default async function Home() {
  await connection(); // render per request: the backend is not running at build time
  const [rising, trending, seasonal, dayTrip, events, restaurants, facets] = await Promise.all([
    api.rankings("rising", {}, 20),
    api.rankings("trending"),
    api.rankings("seasonal", {}, 60),
    api.popularNear(OSAKA.lat, OSAKA.lng, 60000, 60),
    api.events("upcoming=true&limit=4"),
    api.restaurants("limit=6"),
    api.facets(),
  ]);
  // A place that is near the top of several lists appears in the first of them only.
  const shown = new Set((trending ?? []).slice(0, 5).map((it) => it.id));
  // And no more than two or three of a kind, so that winter is not hot springs alone.
  const fresh = <T extends SceneFacts & { id: string }>(list: T[] | null, count: number): T[] => {
    const seen: Record<string, number> = {};
    const rest: T[] = [], picked: T[] = [];
    for (const it of list ?? []) {
      if (shown.has(it.id)) continue;
      const kind = sceneKind(it);
      seen[kind] = (seen[kind] ?? 0) + 1;
      (seen[kind] <= count / 3 ? picked : rest).push(it);
    }
    picked.splice(count);
    picked.push(...rest.slice(0, count - picked.length));
    picked.forEach((it) => shown.add(it.id));
    return picked;
  };
  const risingNow = fresh(rising, 8), nearOsaka = fresh(dayTrip, 8), inSeason = fresh(seasonal, 8);
  const themes = (facets?.themes ?? []).filter((t) => t.count >= 3).slice(0, 7);

  return (
    <main>
      <section className="hero">
        <HeroArt />
        <div className="hero-inner">
          <h1>今、行く価値のある場所。</h1>
          <p>
            {facets?.total ? `関西の${facets.total.toLocaleString()}か所から、` : "関西の旅先を、"}
            話題と季節をもとに選びました。料金や営業時間、行き方もまとめて確かめられます。
          </p>
          <form action="/search" method="get" role="search" className="search-box">
            <input name="q" type="search" placeholder="場所の名前、温泉、紅葉など" aria-label="スポットを検索" />
            <button type="submit" className="primary"><Search size={18} />検索</button>
          </form>
          {themes.length > 0 && (
            <div className="chips">
              {themes.map((t) => (
                <Link key={t.value} className="chip" href={`/ranking?theme=${encodeURIComponent(t.value)}`}>{THEMES[t.value] ?? t.label}</Link>
              ))}
            </div>
          )}
        </div>
      </section>

      <Section title="今週のおすすめ" href="/ranking">
        {trending?.length ? (
          <div className="featured">
            <FeatureCard item={trending[0]} />
            <ol className="rows" start={2}>
              {trending.slice(1, 5).map((it, i) => <li key={it.id}><RankingRow item={it} rank={i + 2} /></li>)}
            </ol>
          </div>
        ) : <Pending />}
      </Section>

      <Section title="急上昇中" href="/ranking?kind=rising">
        {risingNow.length
          ? <div className="rail">{risingNow.map((it) => <RankingCard key={it.id} item={it} />)}</div>
          : <Pending />}
      </Section>

      <Section title="大阪から日帰り" href="/planner" more="旅プランを作る">
        {nearOsaka.length
          ? <div className="grid">{nearOsaka.map((s) => <SpotCard key={s.id} spot={s} />)}</div>
          : <Pending />}
      </Section>

      <Section title={`${seasonLabel(currentSeason())}に行きたい場所`} href="/ranking?kind=seasonal">
        {inSeason.length
          ? <div className="rail">{inSeason.map((it) => <RankingCard key={it.id} item={it} />)}</div>
          : <Pending />}
      </Section>

      <Section title="もうすぐのイベント" href="/events">
        {events?.length
          ? <ul className="columns">{events.map((e) => <li key={e.id}><EventCard event={e} /></li>)}</ul>
          : <p className="muted">現在登録されている近日のイベントはありません。</p>}
      </Section>

      {!!restaurants?.length && (
        <Section title="食べる" href="/food">
          <ul className="columns">{restaurants.map((r) => <li key={r.id}><FoodRow restaurant={r} /></li>)}</ul>
        </Section>
      )}
    </main>
  );
}
