// Central API helpers + types shared across pages.
// Server components use BACKEND_URL (docker-internal, e.g. http://backend:8000).
// Client components use NEXT_PUBLIC_BACKEND_URL (browser-reachable, e.g. localhost:8000).

export const serverBase = () => process.env.BACKEND_URL || "http://localhost:8000";
export const browserBase = () =>
  process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000";

export interface Spot {
  id: string;
  name: string;
  name_en?: string | null;
  description?: string | null;
  category?: string | null;
  subcategory?: string | null;
  best_season?: string | null;
  recommended_stay_minutes?: number | null;
  estimated_budget_min?: number | null;
  estimated_budget_max?: number | null;
  access_text?: string | null;
  car_free?: string | null;
  official_url?: string | null;
  image_url?: string | null;
  image_license?: string | null;
  source_url?: string | null;
  status: string;
  lat?: number | null;
  lng?: number | null;
  distance_m?: number | null;
  ai_summary?: string | null;
  tags: string[];
  travel_types: string[];
  ai_confidence?: number | null;
  trend_score?: number | null;
}

/** Where a collected value came from. */
export interface FactSource {
  source: string;
  url?: string | null;
  as_of?: string | null;
}

/** One spot with what is known about visiting it; from /spots/{id}. */
interface NamedText { name: string; text: string }
export interface Guide {
  topics: string[];
  lead: string;
  highlights: NamedText[];
  activities: NamedText[];
  story?: string | null;
  story_en?: string | null;
  sources: { label: string; url: string; opened: boolean }[];
  as_of: string;
}
export interface LessonUnit { id: string; kind: "era" | "topic"; label: string; grade: string; text: string; url: string }
export interface LessonReader { id: string; label: string }
/** What a place means in history, at school and in the world, and for whom it is worth a visit. */
export interface Lesson {
  meaning: string;
  world?: string | null;
  heritage: boolean;
  charm: string;
  see: string;
  units: LessonUnit[];
  who: LessonReader[];
  sources: Guide["sources"];
  as_of: string;
}
export interface LessonListItem extends Pick<Lesson, "heritage" | "charm" | "units" | "who"> {
  id: string;
  name: string;
  prefecture_code?: string | null;
  prefecture?: string | null;
}
export interface GuideListItem {
  id: string;
  name: string;
  prefecture_code?: string | null;
  prefecture?: string | null;
  category?: string | null;
  subcategory?: string | null;
  estimated_budget_min?: number | null;
  estimated_budget_max?: number | null;
  topics: string[];
  lead: string;
  activities: string[];
}

export interface SpotDetail extends Spot {
  guide?: Guide | null;
  lesson?: Lesson | null;
  hours_today?: string | null;
  hours_week: string[];
  hours_note?: string | null;
  price_text?: string | null;
  image_page_url?: string | null;
  facts: Record<string, FactSource | undefined>;
}

/** What a map marker needs; from /spots/pins. */
export interface SpotPin {
  id: string;
  name: string;
  category?: string | null;
  lat: number;
  lng: number;
  trend_score?: number | null;
}

export interface RestaurantPin {
  id: string;
  name: string;
  category?: string | null;
  lat: number;
  lng: number;
  price_min?: number | null;
  price_max?: number | null;
  url?: string | null;
}

export interface Facet { value: string; label: string; count: number; }
/** Filter values that some spot actually has; from /spots/facets. */
export interface Facets {
  total: number;
  with_budget: number;
  prefectures: Facet[];
  categories: Facet[];
  travel_types: Facet[];
  themes: Facet[];
  foods: Facet[];
  transports: Facet[];
}

/** The same for restaurants; from /restaurants/facets. */
export interface RestaurantFacets { total: number; with_price: number; prefectures: Facet[]; kinds: Facet[]; }

export interface RankingItem {
  id: string;
  name: string;
  category?: string | null;
  subcategory?: string | null;
  tags: string[];
  car_free?: string | null;
  prefecture?: string | null;
  estimated_budget_min?: number | null;
  estimated_budget_max?: number | null;
  lat?: number | null;
  lng?: number | null;
  image_url?: string | null;
  ai_summary?: string | null;
  ai_confidence?: number | null;
  trend_score: number;
  growth_score: number;
  engagement_score: number;
  recency_score: number;
  seasonality_score: number;
  source_diversity_score: number;
  novelty_score: number;
  data_confidence_score: number;
  is_reference: boolean;
  score_date: string;
}

/** Within ten minutes on foot of a restaurant. */
export interface CarPark {
  name: string;
  kind: "public" | "mall";
  capacity?: number | null;
  fee?: string | null;
  free?: string | null;
  hours?: string | null;
  note?: string | null;
  url?: string | null;
  source_url: string;
  license_note: string;
  as_of: string;
  distance_m: number;
}

export interface Restaurant {
  id: string;
  name: string;
  category?: string | null;
  price_min?: number | null;
  price_max?: number | null;
  fish: boolean;
  meat: boolean;
  vegetarian: boolean;
  vegan: boolean;
  local_specialty: boolean;
  buffet: boolean;
  /** null: not known. partner: a car park the shop has an arrangement with. */
  parking?: "own" | "partner" | "none" | null;
  parking_text?: string | null;
  price_text?: string | null;
  car_park?: CarPark | null;
  prefecture?: string | null;
  description?: string | null;
  access_text?: string | null;
  hours_today?: string | null;
  /** How old the price and the hours are. */
  as_of?: string | null;
  license_note?: string | null;
  official_url?: string | null;
  image_url?: string | null;
  source_url?: string | null;
  lat?: number | null;
  lng?: number | null;
  distance_m?: number | null;
}

export interface EventItem {
  id: string;
  name: string;
  description?: string | null;
  category?: string | null;
  subcategory?: string | null;
  lat?: number | null;
  lng?: number | null;
  prefecture?: string | null;
  start_at?: string | null;
  end_at?: string | null;
  venue?: string | null;
  time_text?: string | null;
  price_text?: string | null;
  official_url?: string | null;
  image_url?: string | null;
  source_url?: string | null;
  license_note?: string | null;
}

// Public data is the same for every visitor, so the Next.js server reuses each
// response for a minute instead of asking the backend on every page view.
const PUBLIC_TTL = 60;
/** Marks those responses, so that an admin edit can refresh them at once. */
export const PUBLIC_TAG = "public";

async function getJSON<T>(url: string, init: RequestInit): Promise<T | null> {
  try {
    const res = await fetch(url, init);
    if (!res.ok) return null;
    return (await res.json()) as T;
  } catch {
    return null;
  }
}

// Identifies this server to the backend's rate limiter, which would otherwise
// count all visitors' pages as one client. Server-side only.
const internalHeaders = (): Record<string, string> => {
  const key = process.env.INTERNAL_API_KEY;
  return key ? { "X-Internal-Key": key } : {};
};

const getPublic = <T>(path: string) =>
  getJSON<T>(`${serverBase()}/api/v1/${path}`, {
    headers: internalHeaders(),
    next: { revalidate: PUBLIC_TTL, tags: [PUBLIC_TAG] },
  });

// Admin key is server-side only (never exposed to the browser).
const getAdmin = <T>(path: string) => {
  const key = process.env.ADMIN_API_KEY;
  return getJSON<T>(`${serverBase()}/api/v1/admin/${path}`, {
    headers: { ...internalHeaders(), ...(key ? { "X-Admin-Key": key } : {}) },
    cache: "no-store",
  });
};

// ---- server-side fetchers ----
export const api = {
  rankings: (kind: string, filters: object = {}, limit = 12) => {
    const query = new URLSearchParams({ limit: String(limit) });
    for (const [key, value] of Object.entries(filters)) if (value) query.set(key, value);
    return getPublic<RankingItem[]>(`rankings/${kind}?${query}`);
  },
  facets: () => getPublic<Facets>("spots/facets"),
  guides: (theme: string) => getPublic<GuideListItem[]>(`guides?theme=${theme}`),
  guideThemes: () => getPublic<Facet[]>("guides/themes"),
  lessons: () => getPublic<LessonListItem[]>("learn"),
  rides: () => getPublic<{ rides: RideItem[]; views: RideView[]; as_of?: string | null }>("rides"),
  ride: (id: string) => getPublic<Ride>(`rides/${encodeURIComponent(id)}`),
  spot: (id: string) => getPublic<SpotDetail>(`spots/${encodeURIComponent(id)}`),
  similarSpots: (id: string, limit = 6) =>
    getPublic<Spot[]>(`spots/${encodeURIComponent(id)}/similar?limit=${limit}`),
  // Free text would grow the cache without bound, and it is driven directly by
  // one visitor, so it is not cached and counts against that visitor's limit.
  search: (q: string, category: string, visitorIp: string | null) =>
    getJSON<Spot[]>(
      `${serverBase()}/api/v1/search?q=${encodeURIComponent(q)}${category ? `&category=${encodeURIComponent(category)}` : ""}`,
      { cache: "no-store", headers: visitorIp ? { "X-Forwarded-For": visitorIp } : {} }
    ),
  nearbySpots: (lat: number, lng: number, radius = 8000, limit = 7) =>
    getPublic<Spot[]>(`spots/nearby?lat=${lat}&lng=${lng}&radius=${radius}&limit=${limit}`),
  popularNear: (lat: number, lng: number, radius: number, limit: number) =>
    getPublic<Spot[]>(`spots/nearby?lat=${lat}&lng=${lng}&radius=${radius}&limit=${limit}&sort=popular`),
  nearbyRestaurants: (lat: number, lng: number, extra = "") =>
    getPublic<Restaurant[]>(`restaurants/nearby?lat=${lat}&lng=${lng}&limit=6${extra}`),
  pins: () => getPublic<SpotPin[]>("spots/pins?limit=5000"),
  restaurants: (params = "") => getPublic<Restaurant[]>(`restaurants?${params}`),
  /** The nearest car park to each of these places, in the same order. */
  carParksAt: (places: { lat: number; lng: number }[]) =>
    getPublic<(CarPark | null)[]>(`restaurants/car-parks?${new URLSearchParams(places.map((p) => ["at", `${p.lat},${p.lng}`]))}`),
  restaurantFacets: () => getPublic<RestaurantFacets>("restaurants/facets"),
  events: (params = "") => getPublic<EventItem[]>(`events?${params}`),
  admin: getAdmin,
};

/** 無料 / ¥400 / ¥800–¥20,000; null when nothing is known. */
export function priceRange(min?: number | null, max?: number | null): string | null {
  if (min == null && max == null) return null;
  if ((max ?? min) === 0) return "無料";
  return min === max || max == null || min == null ? yen(min ?? max) : `${yen(min)}–${yen(max)}`;
}

export const yen = (n?: number | null) => (n == null ? "—" : `¥${n.toLocaleString()}`);

export interface RideStop { name: string; lat?: number | null; lng?: number | null; text?: string | null; }
export interface RideView extends RideStop {
  pref: string; kind: string; why: string; station?: string | null; station_km?: number | null; care?: string | null;
  page: string; label: string; opened: boolean; rides: string[];
}
export interface RideItem {
  id: string; name: string; prefs: string[]; km: number; climb_m?: number | null; hours?: number | null;
  level: number; shape: string; start: string; about: string; stops: RideStop[];
}
export interface RidePlace {
  id: string; name: string; category?: string | null; lat: number; lng: number; price_min?: number | null; price_max?: number | null;
  url?: string | null; off_m: number; km?: number | null; stop?: number | null;
}
export interface Ride extends RideItem {
  how: string[]; care: string[]; line?: string | null; profile: [number, number][]; page: string; credit: string;
  links: { label: string; url: string }[]; as_of: string; spots: RidePlace[]; food: RidePlace[];
}
