// Used by both the server page and the client-side filters.
export interface FoodFilterValues { prefecture: string; kind: string; price: string; }

export const MEAL_PRICES: Record<string, string> = {
  "1000": "1,000円以内で食べられる", "2000": "2,000円以内で食べられる", "5000": "5,000円以内で食べられる",
};

export function foodHref(values: FoodFilterValues, page = 1): string {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(values)) if (value) query.set(key, value);
  if (page > 1) query.set("page", String(page));
  return query.size ? `/food?${query}` : "/food";
}

const FLAGS = ["fish", "meat", "vegetarian"];

/** The same choice for the API. */
export function foodQuery({ prefecture, kind, price }: FoodFilterValues): URLSearchParams {
  const query = new URLSearchParams();
  if (/^\d{2}$/.test(prefecture)) query.set("prefecture", prefecture);
  if (/^[a-z-]{1,40}$/.test(kind)) query.set(FLAGS.includes(kind) ? "flag" : "category", kind);
  if (price in MEAL_PRICES) query.set("max_price", price);
  return query;
}
