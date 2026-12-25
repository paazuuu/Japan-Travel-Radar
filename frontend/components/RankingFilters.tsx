"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useOptimistic, useTransition } from "react";
import type { Facets } from "../lib/api";
import { rankingHref, type RankingFilterValues } from "../lib/ranking";
import { BUDGETS, CATEGORIES, TRAVEL_TYPES } from "../lib/categories";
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

  return (
    <div className="filters" aria-busy={pending}>
      <FilterSelect label="地域" name="prefecture" value={values.prefecture}
        options={facetOptions(facets?.prefectures)} onChange={set("prefecture")} />
      <FilterSelect label="カテゴリ" name="category" value={values.category}
        options={facetOptions(facets?.categories, CATEGORIES)} onChange={set("category")} />
      <FilterSelect label="旅行タイプ" name="travel_type" value={values.travel_type}
        options={facetOptions(facets?.travel_types, TRAVEL_TYPES)} onChange={set("travel_type")} />
      <FilterSelect label="予算（1人）" name="max_budget" value={values.max_budget} all="指定なし"
        options={Object.entries(BUDGETS)} onChange={set("max_budget")} />
      {Object.values(values).some(Boolean) && (
        <Link href={`/ranking?kind=${kind}`} scroll={false} className="small filter-clear">条件をクリア</Link>
      )}
    </div>
  );
}
