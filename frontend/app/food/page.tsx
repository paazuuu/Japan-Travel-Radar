import type { Metadata } from "next";
import Link from "next/link";
import { Credits } from "../../components/Credits";
import { FoodFilters } from "../../components/FoodFilters";
import { FoodRow } from "../../components/FoodRow";
import { Empty } from "../../components/Place";
import { api } from "../../lib/api";
import { foodHref, foodQuery } from "../../lib/food";
import { hasShopSearch } from "../../lib/hotpepper";

export const metadata: Metadata = {
  title: "グルメ", description: "関西の飲食店を、自治体の公開情報や観光サイトから集めています。料金、営業時間、駐車場、行き方が分かります。",
};
const PAGE = 30;

export default async function FoodPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const sp = await searchParams;
  const one = (key: string) => (typeof sp[key] === "string" ? sp[key] : "");
  const values = { prefecture: one("prefecture"), kind: one("kind"), price: one("price"), car: one("car") };
  const page = Math.min(Math.max(1, Math.trunc(Number(one("page"))) || 1), 200);
  const query = foodQuery(values);
  query.set("limit", String(PAGE + 1)); // one more tells whether there is another page
  query.set("offset", String((page - 1) * PAGE));
  const [found, facets] = await Promise.all([api.restaurants(query.toString()), api.restaurantFacets()]);
  const restaurants = found?.slice(0, PAGE) ?? [];
  const more = (found?.length ?? 0) > PAGE;

  return (
    <main>
      <h1>グルメ</h1>
      <FoodFilters values={values} facets={facets} />
      {hasShopSearch && <p><Link className="link-inline tap" href="/food/search">食べ放題・飲み放題・駐車場ありのお店を、ホットペッパーグルメで探す</Link></p>}
      <p className="note">料金と営業時間は、書いてある時点のものです。年末年始やお盆は休むお店があります。「お店の駐車場」と書いていないお店は、駐車場があるか分かっていません。お店にないときや分からないときは、歩いて10分以内の公営駐車場と商業施設の駐車場を載せています。商業施設の無料時間は、その施設で買い物をした場合のものです。行く前にお店と駐車場へ確認してください。</p>
      {restaurants.length > 0 && (
        <>
          <ul className="list two">{restaurants.map((r) => <li key={r.id}><FoodRow restaurant={r} details level="h2" /></li>)}</ul>
          {(page > 1 || more) && (
            <nav className="pager" aria-label="ページ">
              {page > 1 && <Link className="tap" href={foodHref(values, page - 1)}>前の{PAGE}件</Link>}
              <span>{page}ページ目</span>
              {more && <Link className="tap" href={foodHref(values, page + 1)}>次の{PAGE}件</Link>}
            </nav>
          )}
          <Credits of={[...restaurants, ...restaurants.flatMap((r) => r.car_park ?? [])]} />
        </>
      )}
      {found === null && <p className="muted">お店を読み込めませんでした。時間をおいて再度お試しください。</p>}
      {found?.length === 0 && (
        facets?.total
          ? <Empty action={["/food", "すべてのお店を見る"]}>この条件に合うお店はありません。</Empty>
          : <Empty action={["/map", "地図で探す"]}>お店の情報を集めているところです。</Empty>
      )}
    </main>
  );
}
