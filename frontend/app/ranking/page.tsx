import Link from "next/link";
import { RankingFilters } from "../../components/RankingFilters";
import { RankingCard } from "../../components/SpotCard";
import { api } from "../../lib/api";
import { BUDGETS, FOODS, PERIODS, TRAVEL_TYPES } from "../../lib/categories";
import { rankingHref } from "../../lib/ranking";

const KINDS: [string, string][] = [
  ["trending", "総合"],
  ["rising", "急上昇"],
  ["new", "新着"],
  ["seasonal", "季節"],
  ["popular", "人気"],
  ["food", "食"],
];

export default async function RankingPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const sp = await searchParams;
  const facets = await api.facets();
  // Known values only: each distinct combination is cached separately.
  const pick = (key: string, known: string[]) => {
    const value = sp[key];
    return typeof value === "string" && known.includes(value) ? value : "";
  };
  const kind = pick("kind", KINDS.map(([k]) => k)) || "trending";
  const values = {
    prefecture: pick("prefecture", (facets?.prefectures ?? []).map((f) => f.value)),
    category: pick("category", (facets?.categories ?? []).map((f) => f.value)),
    travel_type: pick("travel_type", Object.keys(TRAVEL_TYPES)),
    max_budget: pick("max_budget", Object.keys(BUDGETS)),
    theme: pick("theme", (facets?.themes ?? []).map((f) => f.value)),
    food: pick("food", Object.keys(FOODS)),
    transport: pick("transport", ["transit", "station"]),
    period: pick("period", Object.keys(PERIODS)),
  };
  const filtered = Object.values(values).some(Boolean);
  const items = await api.rankings(kind, values, 30);

  return (
    <main>
      <h1>ランキング</h1>
      <div className="tabs">
        {KINDS.map(([k, label]) => (
          <Link key={k} href={rankingHref(k, values)} className={k === kind ? "active" : ""}>{label}</Link>
        ))}
      </div>
      <RankingFilters kind={kind} values={values} facets={facets} />
      {values.max_budget && facets && (
        <p className="small muted">
          予算が分かるスポット（全{facets.total.toLocaleString()}件中{facets.with_budget.toLocaleString()}件）だけを対象にしています。
        </p>
      )}
      {(values.travel_type || values.theme) && (
        <p className="small muted">テーマと旅行タイプは、場所の種類と説明から自動で判定した目安です。</p>
      )}
      {values.food && (
        <p className="small muted">
          歩いて約1km以内に、選んだ料理のお店があるスポットです。
          {["vegetarian", "vegan"].includes(values.food) && "食材の制限がある方は、行く前にお店へ確認してください。"}
        </p>
      )}
      {values.transport && facets && (
        <p className="small muted">
          行き方が分かるスポット（全{facets.total.toLocaleString()}件中{(facets.transports[0]?.count ?? 0).toLocaleString()}件）だけを対象にしています。
          {values.transport === "station" && "駅から徒歩15分以内が目安です。"}
        </p>
      )}
      <p className="small muted">
        スコアは日次更新。サンプルや情報源が少ない項目は「参考値」表示です（更新日: {items?.[0]?.score_date ?? "—"}）。
      </p>
      <div className="grid">
        {(items ?? []).map((it, i) => <RankingCard key={it.id} item={it} rank={i + 1} />)}
      </div>
      {items === null && <p className="muted">ランキングを読み込めませんでした。時間をおいて再度お試しください。</p>}
      {items?.length === 0 && (
        <p className="muted">
          {filtered || kind === "food"
            ? <>条件に合うスポットがありません。<Link href="/ranking" className="link-inline">すべての総合ランキングを見る</Link></>
            : "データがありません。scripts/rank.sh を実行してください。"}
        </p>
      )}
    </main>
  );
}
