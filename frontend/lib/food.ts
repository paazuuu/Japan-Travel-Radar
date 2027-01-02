// Used by both the server pages and the client-side filters.
export interface FoodFilterValues { prefecture: string; kind: string; price: string; car: string; }

/** By the cheapest meal: [more than, at most] yen. The keys are in the address of the page. */
const BANDS: Record<string, [over: number | null, max: number | null, label: string]> = {
  "1000": [null, 1000, "1,000円まで"], "1000-2000": [1000, 2000, "1,000〜2,000円"],
  "2000-5000": [2000, 5000, "2,000〜5,000円"], "5000-": [5000, null, "5,000円から"],
};
export const MEAL_PRICES = Object.fromEntries(Object.entries(BANDS).map(([key, [, , label]]) => [key, label]));

export function hrefWith(path: string, values: object, page = 1): string {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(values)) if (value) query.set(key, value);
  if (page > 1) query.set("page", String(page));
  return query.size ? `${path}?${query}` : path;
}
export const foodHref = (values: FoodFilterValues, page = 1) => hrefWith("/food", values, page);

const FLAGS = ["fish", "meat", "vegetarian", "buffet"];

/** The same choice for the API. */
export function foodQuery({ prefecture, kind, price, car }: FoodFilterValues): URLSearchParams {
  const query = new URLSearchParams();
  if (/^\d{2}$/.test(prefecture)) query.set("prefecture", prefecture);
  if (/^[a-z-]{1,40}$/.test(kind)) query.set(FLAGS.includes(kind) ? "flag" : "category", kind);
  const [over, max] = Object.hasOwn(BANDS, price) ? BANDS[price] : [null, null];
  if (over != null) query.set("over_price", String(over));
  if (max != null) query.set("max_price", String(max));
  if (car) query.set(car === "own" ? "parking" : "car_park", "true");
  return query;
}
