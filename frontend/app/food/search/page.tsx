import type { Metadata } from "next";
import Link from "next/link";
import { CarParkLine } from "../../../components/CarParkLine";
import { Empty } from "../../../components/Place";
import { api, type CarPark } from "../../../lib/api";
import { hrefWith } from "../../../lib/food";
import { DINNER_PRICES, findShops, hasShopSearch, PAGE, PREFECTURES, type Shop, type ShopFilterValues } from "../../../lib/hotpepper";

export const metadata: Metadata = { title: "食べ放題・駐車場でお店を探す", robots: { index: false } };

const CHECKS = [["free_food", "食べ放題"], ["free_drink", "飲み放題"], ["parking", "駐車場あり"], ["lunch", "ランチあり"]] as const;

function ShopRow({ shop: s, park }: { shop: Shop; park?: CarPark | null }) {
  const lines = [["食べ放題", s.free_food], ["飲み放題", s.free_drink], ["お店の駐車場", s.parking], ["営業時間", s.open], ["定休日", s.close]];
  return (
    <div className="food">
      <h2 className="name">{s.name}</h2>
      <b className="food-price">{s.budget?.name || "料金不明"}</b>
      <p className="place-meta">{[s.genre.name, s.access].filter(Boolean).join("　")}</p>
      {(s.budget?.average || s.budget_memo) && <p className="place-meta">平均予算: {[s.budget?.average, s.budget_memo].filter(Boolean).join("　")}</p>}
      {lines.map(([label, value]) => value && <p key={label} className="place-meta">{label}: {value}</p>)}
      {park && <CarParkLine park={park} />}
      <p className="facts-line">
        <a className="link-inline tap" href={s.urls.pc} target="_blank" rel="noreferrer">ホットペッパーで見る</a>
        <a className="link-inline tap" href={`https://www.google.com/maps/dir/?api=1&destination=${s.lat},${s.lng}`} target="_blank" rel="noreferrer">経路</a>
      </p>
    </div>
  );
}

export default async function ShopSearchPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const sp = await searchParams;
  const one = (key: string) => (typeof sp[key] === "string" ? sp[key] : "");
  const values: ShopFilterValues = {
    prefecture: one("prefecture"), price: one("price"), free_food: one("free_food"), free_drink: one("free_drink"),
    parking: one("parking"), lunch: one("lunch"), keyword: one("keyword"), near: one("near"),
  };
  const place = one("place").slice(0, 60);
  const page = Math.min(Math.max(1, Math.trunc(Number(one("page"))) || 1), 50);
  const asked = hasShopSearch && Object.values(values).some(Boolean);
  const found = asked ? await findShops(values, page) : null;
  // Only where the shop has none of its own.
  const without = (found?.shops ?? []).filter((s) => !/^あり/.test(s.parking ?? ""));
  const parks = without.length ? await api.carParksAt(without) : null;
  const parkOf = new Map(without.map((s, i) => [s.id, parks?.[i]]));
  const href = (p: number) => hrefWith("/food/search", { ...values, place }, p);

  return (
    <main>
      <h1>食べ放題・駐車場でお店を探す</h1>
      {!hasShopSearch && <Empty action={["/food", "グルメの一覧を見る"]}>この検索はまだ使えません。サイトの設定に、ホットペッパーの無料のAPIキーを入れると使えるようになります。</Empty>}
      {hasShopSearch && (
        <form action="/food/search" method="get" className="shop-search">
          <div className="filters">
            {values.near
              ? <p className="filter-clear">{place || "選んだ場所"}から2km以内　<Link className="link-inline" href="/food/search">府県から探す</Link></p>
              : (
                <label className="filter"><span>地域</span>
                  <select name="prefecture" defaultValue={values.prefecture || "27"}>
                    {Object.entries(PREFECTURES).map(([code, name]) => <option key={code} value={code}>{name}</option>)}
                  </select>
                </label>
              )}
            <label className="filter"><span>夜の予算（1人）</span>
              <select name="price" defaultValue={values.price}>
                <option value="">指定なし</option>
                {Object.entries(DINNER_PRICES).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
              </select>
            </label>
            <label className="filter"><span>言葉（駅名、料理など）</span><input name="keyword" type="search" defaultValue={values.keyword} maxLength={50} /></label>
          </div>
          {values.near && <><input type="hidden" name="near" value={values.near} /><input type="hidden" name="place" value={place} /></>}
          <p>{CHECKS.map(([key, label]) => <label key={key} className="check tap"><input type="checkbox" name={key} value="1" defaultChecked={values[key] === "1"} />{label}</label>)}</p>
          <button type="submit" className="primary">探す</button>
        </form>
      )}
      {asked && found === null && <p className="muted">お店を読み込めませんでした。時間をおいて再度お試しください。</p>}
      {found?.shops.length === 0 && <Empty action={["/food/search", "条件を選び直す"]}>この条件に合うお店はありません。</Empty>}
      {found && found.shops.length > 0 && (
        <>
          <p className="muted">{found.total.toLocaleString()}件</p>
          <ul className="list two">{found.shops.map((s) => <li key={s.id}><ShopRow shop={s} park={parkOf.get(s.id)} /></li>)}</ul>
          {(page > 1 || found.total > page * PAGE) && (
            <nav className="pager" aria-label="ページ">
              {page > 1 && <Link className="tap" href={href(page - 1)}>前の{PAGE}件</Link>}
              <span>{page}ページ目</span>
              {found.total > page * PAGE && <Link className="tap" href={href(page + 1)}>次の{PAGE}件</Link>}
            </nav>
          )}
        </>
      )}
      {hasShopSearch && <p className="credit">Powered by <a className="link-inline" href="http://webservice.recruit.co.jp/">ホットペッパーグルメ Webサービス</a></p>}
    </main>
  );
}
