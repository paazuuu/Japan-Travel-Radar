"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useOptimistic, useTransition } from "react";
import type { RestaurantFacets } from "../lib/api";
import { FOODS } from "../lib/categories";
import { foodHref, MEAL_PRICES, type FoodFilterValues } from "../lib/food";
import { CUISINES } from "../lib/labels";
import { facetOptions, FilterSelect } from "./FilterSelect";

export function FoodFilters({ values: applied, facets }: { values: FoodFilterValues; facets: RestaurantFacets | null }) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const [values, setValues] = useOptimistic(applied);
  const set = (key: keyof FoodFilterValues) => (value: string) =>
    startTransition(() => {
      const next = { ...values, [key]: value };
      setValues(next);
      router.push(foodHref(next), { scroll: false });
    });
  return (
    <div className="filters" aria-busy={pending}>
      <FilterSelect label="地域" name="prefecture" value={values.prefecture} options={facetOptions(facets?.prefectures)} onChange={set("prefecture")} />
      <FilterSelect label="種類" name="kind" value={values.kind} options={facetOptions(facets?.kinds, { ...CUISINES, ...FOODS })} onChange={set("kind")} />
      <FilterSelect label="料金（1人）" name="price" value={values.price} all="指定なし" options={Object.entries(MEAL_PRICES)} onChange={set("price")} />
      <FilterSelect label="車で行く" name="car" value={values.car} all="指定なし" options={[["own", "お店の駐車場がある（提携も）"], ["1", "お店か、歩いて10分以内にある"]]} onChange={set("car")} />
      {Object.values(values).some(Boolean) && <Link href="/food" scroll={false} className="small filter-clear">条件をクリア</Link>}
    </div>
  );
}
