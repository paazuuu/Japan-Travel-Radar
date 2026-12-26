// Used by both the server page and the client-side filters.
export interface RankingFilterValues {
  prefecture: string;
  category: string;
  travel_type: string;
  max_budget: string;
  theme: string;
  food: string;
  transport: string;
  period: string;
}

export function rankingHref(kind: string, values: RankingFilterValues): string {
  const query = new URLSearchParams({ kind });
  for (const [key, value] of Object.entries(values)) if (value) query.set(key, value);
  return `/ranking?${query}`;
}
