import type { Metadata } from "next";
import Link from "next/link";
import { FoodRow } from "../../components/FoodRow";
import { Empty } from "../../components/SpotCard";
import { api } from "../../lib/api";

export const metadata: Metadata = { title: "グルメ", description: "関西で食べられる、魚・肉・郷土料理のお店の一覧です。" };

export default async function FoodPage({
  searchParams,
}: {
  searchParams: Promise<{ fish?: string }>;
}) {
  const sp = await searchParams;
  const filter = sp.fish === "true" ? "fish=true&" : "";
  const restaurants = await api.restaurants(`${filter}limit=60`);

  return (
    <main>
      <h1>グルメ</h1>
      <p className="lead">関西で食べられる、魚・肉・郷土料理のお店です。</p>
      <div className="tabs">
        <Link href="/food" className={!sp.fish ? "active" : ""}>すべて</Link>
        <Link href="/food?fish=true" className={sp.fish === "true" ? "active" : ""}>魚・海鮮</Link>
      </div>
      {restaurants?.length
        ? <ul className="columns">{restaurants.map((r) => <li key={r.id}><FoodRow restaurant={r} details level="h2" /></li>)}</ul>
        : <Empty kind="food" action={["/map", "地図で探す"]}>お店の情報を集めているところです。</Empty>}
    </main>
  );
}
