"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useOptimistic, useState, useTransition } from "react";
import type { Facet, Facets } from "../lib/api";
import { rankingHref, type RankingFilterValues } from "../lib/ranking";
import { BUDGETS, CATEGORIES, FOODS, PERIODS, THEMES, TRANSPORTS, TRAVEL_TYPES } from "../lib/categories";
import { FilterSelect, facetOptions } from "./FilterSelect";

export function RankingFilters({ kind, values: applied, facets }: {
  kind: string; values: RankingFilterValues; facets: Facets | null;
}) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  // Keep showing the new choice while its results load.
  const [values, setValues] = useOptimistic(applied);
  // The choice lives in the address, so it can be shared and "back" undoes it.
  const set = (key: keyof RankingFilterValues) => (value: string) =>
    startTransition(() => {
      const next = { ...values, [key]: value };
      setValues(next);
      router.push(rankingHref(kind, next), { scroll: false });
    });

  const more = [values.travel_type, values.food, values.transport, values.period].filter(Boolean).length;
  const [open, setOpen] = useState(more > 0);
  // A choice that no spot has is not offered at all.
  const facet = (label: string, name: keyof RankingFilterValues, facets: Facet[] | undefined, labels?: Record<string, string>) =>
    (facets ?? []).length > 0 && (
      <FilterSelect label={label} name={name} value={values[name]} options={facetOptions(facets, labels)} onChange={set(name)} />
    );

  return (
    <div className="filters" aria-busy={pending}>
      <FilterSelect label="地域" name="prefecture" value={values.prefecture}
        options={facetOptions(facets?.prefectures)} onChange={set("prefecture")} />
      {facet("テーマ", "theme", facets?.themes, THEMES)}
      <FilterSelect label="カテゴリ" name="category" value={values.category}
        options={facetOptions(facets?.categories, CATEGORIES)} onChange={set("category")} />
      <FilterSelect label="予算（1人）" name="max_budget" value={values.max_budget} all="指定なし"
        options={Object.entries(BUDGETS)} onChange={set("max_budget")} />
      <details className="filters-more" open={open} onToggle={(e) => setOpen(e.currentTarget.open)}>
        <summary>くわしく絞り込む{more > 0 && `（${more}）`}</summary>
        <div className="filters">
          {facet("旅行タイプ", "travel_type", facets?.travel_types, TRAVEL_TYPES)}
          {facet("近くで食べる", "food", facets?.foods, FOODS)}
          {facet("交通手段", "transport", facets?.transports, TRANSPORTS)}
          <FilterSelect label="スコアの期間" name="period" value={values.period} all="最新"
            options={Object.entries(PERIODS)} onChange={set("period")} />
        </div>
      </details>
      {Object.values(values).some(Boolean) && (
        <Link href={`/ranking?kind=${kind}`} scroll={false} className="small filter-clear">条件をクリア</Link>
      )}
    </div>
  );
}
