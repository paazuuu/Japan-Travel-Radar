import type { Metadata } from "next";
import Link from "next/link";
import { RankingFilters } from "../../components/RankingFilters";
import { Empty, PlaceRow } from "../../components/Place";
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

// The score a list is ordered by; 総合 and 食 use the overall one.
const SCORES = {
  rising: "growth_score", new: "novelty_score", seasonal: "seasonality_score", popular: "engagement_score",
} as Record<string, "growth_score" | "novelty_score" | "seasonality_score" | "engagement_score">;

export const metadata: Metadata = { title: "ランキング", description: "関西の旅先を、総合・急上昇・季節などの点数で並べました。テーマ、予算、交通手段で絞り込めます。" };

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

  const reference = (items ?? []).filter((it) => it.is_reference).length;

  const notes = [
    values.max_budget && facets && `予算が分かるスポット（全${facets.total.toLocaleString()}件中${facets.with_budget.toLocaleString()}件）だけを対象にしています。`,
    (values.travel_type || values.theme) && "テーマと旅行タイプは、場所の種類と説明から自動で判定した目安です。",
    values.food && "歩いて約1km以内に、選んだ料理のお店があるスポットです。",
    ["vegetarian", "vegan"].includes(values.food) && "食材の制限がある方は、行く前にお店へ確認してください。",
    values.transport && facets && `行き方が分かるスポット（全${facets.total.toLocaleString()}件中${(facets.transports[0]?.count ?? 0).toLocaleString()}件）だけを対象にしています。`,
    values.transport === "station" && "「駅から歩ける」は、駅から徒歩15分以内が目安です。",
  ].filter((n): n is string => Boolean(n));

  return (
    <main>
      <h1>ランキング</h1>
      <div className="tabs">
        {KINDS.map(([k, label]) => (
          <Link key={k} href={rankingHref(k, values)} className={k === kind ? "active" : ""}>{label}</Link>
        ))}
      </div>
      <RankingFilters kind={kind} values={values} facets={facets} />
      {notes.length > 0 && <div className="note">{notes.map((n) => <p key={n}>{n}</p>)}</div>}
      {items && items.length > 0 && (
        <ol className="list table">
          {items.map((it, i) => <li key={it.id}><PlaceRow place={it} rank={i + 1} score={it[SCORES[kind] ?? "trend_score"]} text level="h2" /></li>)}
        </ol>
      )}
      {items === null && <p className="muted">ランキングを読み込めませんでした。時間をおいて再度お試しください。</p>}
      {items?.length === 0 && (
        <Empty action={filtered || kind === "food" ? ["/ranking", "条件をすべて外す"] : undefined}>
          {filtered || kind === "food" ? "条件に合うスポットがありません。" : "集計中です。スポットが集まってから数分で表示されます。"}
        </Empty>
      )}
      {!!items?.length && (
        <p className="small muted" style={{ marginTop: "2rem" }}>
          点数は100点満点で、1日1回更新しています（更新日: {items[0].score_date}）。
          {reference === items.length ? "まだ情報源が少ないため、点数はどれも参考値です。"
            : reference > 0 && `情報源が少ない${reference}か所の点数は参考値です: ${items.filter((it) => it.is_reference).map((it) => it.name).join("、")}`}
        </p>
      )}
    </main>
  );
}
