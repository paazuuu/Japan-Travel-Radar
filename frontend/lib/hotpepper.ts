// ホットペッパー グルメサーチAPI (https://webservice.recruit.co.jp/doc/hotpepper/reference.html).
// Server side only: the key must not reach the browser. Its terms: show the
// credit, do not alter what it says, and do not keep it in a database. So every
// search asks anew, apart from a cache of one hour.

const KEY = process.env.HOTPEPPER_API_KEY ?? "";
const API = "https://webservice.recruit.co.jp/hotpepper";
export const PAGE = 20;
export const hasShopSearch = KEY !== "";

export interface Shop {
  id: string;
  name: string;
  address: string;
  lat: number;
  lng: number;
  genre: { name: string };
  budget?: { name?: string; average?: string };
  budget_memo?: string;
  access?: string;
  open?: string;
  close?: string;
  free_food?: string;
  free_drink?: string;
  lunch?: string;
  parking?: string;
  urls: { pc: string };
}

export interface ShopFilterValues {
  prefecture: string; price: string; free_food: string; free_drink: string; parking: string; lunch: string; keyword: string;
  /** "34.6851,135.8430": around this place instead of a prefecture. */
  near: string;
}

export const PREFECTURES: Record<string, string> = {
  "25": "滋賀県", "26": "京都府", "27": "大阪府", "28": "兵庫県", "29": "奈良県", "30": "和歌山県",
};
/** Dinner for one, at most this much; each band is two of Hot Pepper's own. */
const BANDS: Record<string, [over: number, max: number]> = {
  "1000": [0, 1000], "2000": [1000, 2000], "4000": [2000, 4000], "7000": [4000, 7000], "15000": [7000, 15000],
};
export const DINNER_PRICES: Record<string, string> = {
  "1000": "1,000円まで", "2000": "1,000〜2,000円", "4000": "2,000〜4,000円", "7000": "4,000〜7,000円", "15000": "7,000〜15,000円",
};

async function ask(path: string, query: Record<string, string>, revalidate: number) {
  const res = await fetch(`${API}/${path}/v1/?${new URLSearchParams({ key: KEY, format: "json", ...query })}`, {
    next: { revalidate }, signal: AbortSignal.timeout(8000),
  });
  const { results } = await res.json(); // errors also come with status 200
  if (!results || results.error) throw new Error(`Hot Pepper: ${[results?.error].flat()[0]?.message ?? res.status}`);
  return results;
}

/** Their codes for a price band, by the upper end in the name: 「1001～1500円」. */
export function bandCodes(budgets: { code: string; name: string }[], price: string): string[] {
  if (!Object.hasOwn(BANDS, price)) return [];
  const [over, max] = BANDS[price];
  return budgets.filter(({ name }) => {
    const top = Number(/[～〜~]\s*([\d,]+)/.exec(name)?.[1].replaceAll(",", "") ?? NaN);
    return top > over && top <= max;
  }).map((b) => b.code).slice(0, 2); // the API takes two at most
}

export function shopQuery(values: ShopFilterValues, budget: string[]): Record<string, string> {
  const query: Record<string, string> = {};
  const near = /^(-?\d{1,2}(?:\.\d+)?),(-?\d{1,3}(?:\.\d+)?)$/.exec(values.near);
  if (near) Object.assign(query, { lat: near[1], lng: near[2], range: "4" }); // within 2 km, nearest first
  else query.address = PREFECTURES[values.prefecture] ?? PREFECTURES["27"];
  if (budget.length) query.budget = budget.join(",");
  for (const key of ["free_food", "free_drink", "parking", "lunch"] as const) if (values[key]) query[key] = "1";
  if (values.keyword.trim()) query.keyword = values.keyword.trim().slice(0, 50);
  return query;
}

export async function findShops(values: ShopFilterValues, page: number): Promise<{ total: number; shops: Shop[] } | null> {
  try {
    const budget = values.price ? bandCodes((await ask("budget", {}, 86400)).budget, values.price) : [];
    const found = await ask("gourmet", { ...shopQuery(values, budget), start: String((page - 1) * PAGE + 1), count: String(PAGE) }, 3600);
    return { total: Number(found.results_available), shops: found.shop ?? [] };
  } catch (error) {
    console.error(error instanceof Error ? error.message : error); // never the address: the key is in it
    return null;
  }
}
