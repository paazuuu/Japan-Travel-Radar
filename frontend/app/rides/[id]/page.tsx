import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import RideMap from "../../../components/RideMap";
import { api, browserBase, priceRange, type Ride, type RidePlace } from "../../../lib/api";
import { categoryLabel } from "../../../lib/categories";
import { cuisineLabel } from "../../../lib/labels";
import { LEVELS, SHAPES, bikeDirections, prefNames, rideTime } from "../../../lib/rides";

type Props = { params: Promise<{ id: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const ride = await api.ride((await params).id);
  return ride ? { title: ride.name, description: `${ride.km}km。${ride.about}` } : { robots: { index: false } };
}

/** Height over distance; the numbers that matter are written next to it. */
function Profile({ points, name }: { points: [number, number][]; name: string }) {
  const km = points[points.length - 1][0], top = Math.max(...points.map(([, m]) => m)), low = Math.min(...points.map(([, m]) => m));
  const x = (v: number) => (v / km) * 1000, y = (m: number) => 150 - ((m - low) / (top - low || 1)) * 140;
  const line = points.map(([k, m]) => `${x(k).toFixed(0)},${y(m).toFixed(1)}`).join(" ");
  const peak = points.find(([, m]) => m === top)!;
  return (
    <figure className="profile">
      <svg viewBox="0 0 1000 150" preserveAspectRatio="none" role="img" aria-label={`${name}の高さの変化。いちばん高い所は${peak[0]}km地点の${top}m`}>
        <polygon points={`0,150 ${line} 1000,150`} fill="var(--line)" />
        <polyline points={line} fill="none" stroke="var(--ink)" strokeWidth="2" vectorEffect="non-scaling-stroke" />
      </svg>
      <figcaption><span>0km（{points[0][1]}m）</span><span>いちばん高い所 {peak[0]}km・{top}m</span><span>{km}km</span></figcaption>
    </figure>
  );
}

function Places({ ride, places, food = false }: { ride: Ride; places: RidePlace[]; food?: boolean }) {
  const known = ride.stops.filter((s) => s.lat != null);
  const where = (p: RidePlace) => (p.km != null ? `${Math.round(p.km)}km地点` : p.stop != null && known[p.stop - 1] ? `${known[p.stop - 1].name}の近く` : null);
  return (
    <ul className="list two">
      {places.map((p) => {
        const price = priceRange(p.price_min, p.price_max);
        const meta = [where(p), food ? cuisineLabel(p.category) : categoryLabel(p.category), p.off_m >= 100 ? `道から${Math.round(p.off_m / 100) * 100}m` : null].filter(Boolean).join("　");
        const row = <><h3 className="name">{p.name}</h3>{price && <span className="place-facts"><b>{price}</b></span>}<p className="place-meta">{meta}</p></>;
        const href = food ? `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(`${p.name} ${p.lat},${p.lng}`)}` : `/spots/${p.id}`;
        return <li key={p.id}>{food ? <a className="guide-row" href={p.url ?? href} target="_blank" rel="noreferrer">{row}</a> : <Link className="guide-row" href={href}>{row}</Link>}</li>;
      })}
    </ul>
  );
}

export default async function RidePage({ params }: Props) {
  const ride = await api.ride((await params).id);
  if (!ride) notFound();
  const facts = [["距離", `${ride.km}km（${SHAPES[ride.shape]}）`], ["登りの合計", ride.climb_m != null ? `${ride.climb_m.toLocaleString()}m` : "公式の案内なし"],
    ["時間", rideTime(ride.hours) ? `${rideTime(ride.hours)}（休みは別）` : "公式の案内なし"], ["むずかしさ", LEVELS[ride.level]], ["始まり", ride.start], ["府県", prefNames(ride.prefs)]];
  const marks = ride.stops.flatMap((s, i) => (s.lat != null && s.lng != null ? [{ lat: s.lat, lng: s.lng, label: String(i + 1), name: s.name, text: s.text }] : []));
  const directions = ride.shape !== "many" && bikeDirections(ride.stops, ride.shape === "loop");
  const missing = ride.stops.length - marks.length;
  return (
    <main>
      <p><Link className="link-inline tap" href="/rides">自転車のコース一覧</Link></p>
      <h1>{ride.name}</h1>
      <p>{ride.about}</p>
      <dl className="ride-facts">{facts.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>

      <h2>どこを通るか</h2>
      {ride.how.length > 0 && <ul className="plain">{ride.how.map((t) => <li key={t}>{t}</li>)}</ul>}
      {(marks.length > 0 || ride.line) && <RideMap line={ride.line} marks={marks} name={ride.name} />}
      <p className="credit">
        {ride.line
          ? "青い線は、国土交通省が公開しているコースの線です（8m以内の細かい曲がりは省いています）。"
          : "番号は寄る所です。走る道の線は、このサイトでは公開の許しが確かめられないため引いていません。下の公式の地図で見てください。"}
        {missing > 0 && ` ${missing}か所は、正しい位置が分からないので地図にありません。`}
      </p>
      <p className="facts-line">
        {ride.line && <a className="link-inline tap" href={`${browserBase()}/api/v1/rides/${ride.id}.gpx`}>GPXファイルを保存（サイクルコンピューター・地図アプリ用）</a>}
        {directions && <a className="link-inline tap" href={directions} target="_blank" rel="noreferrer">寄る所をつないでGoogleマップで見る</a>}
        {ride.links.map((l) => <a key={l.label} className="link-inline tap" href={l.url} target="_blank" rel="noreferrer">{l.label}</a>)}
      </p>
      {directions && !ride.line && <p className="credit">Googleマップの道順は、公式のコースと違う道になることがあります。</p>}
      {ride.profile.length > 1 && <><h3>高さの変化</h3><Profile points={ride.profile} name={ride.name} /></>}

      <h2>順番に寄る所</h2>
      <ol className="ride-stops">{ride.stops.map((s, i) => <li key={i}><b className="n">{i + 1}</b><div><span className="name">{s.name}</span>{s.text && <p className="place-text">{s.text}</p>}</div></li>)}</ol>

      <h2>気をつけること</h2>
      <ul className="plain">
        {ride.care.map((t) => <li key={t}>{t}</li>)}
        <li>自転車は車道の左側を走る。トンネルに備えてライトをつけ、ヘルメットをかぶる</li>
        <li>工事や大雨で通れないことがある。出かける日に公式のページで確かめる</li>
      </ul>

      {ride.spots.length > 0 && <><h2>道中の見どころ</h2><Places ride={ride} places={ride.spots} /></>}
      {ride.food.length > 0 && <><h2>途中で食べる所</h2><Places ride={ride} places={ride.food} food /></>}

      <p className="credit">
        {ride.as_of.replace(/-0?/g, "/")} に確認: <a className="link-inline" href={ride.page} target="_blank" rel="noreferrer">{ride.credit}</a>{ride.line && "を加工して作成"}。
        見どころと食べる所は、{ride.line ? "線" : "寄る所"}から600m以内にある、このサイトに載っている場所です。
      </p>
    </main>
  );
}
