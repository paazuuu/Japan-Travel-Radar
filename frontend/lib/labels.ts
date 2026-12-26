// Values that sources deliver in English, in words for visitors.
const KINDS: Record<string, string> = {
  temple: "寺院", buddhist: "寺院", shrine: "神社", shinto: "神社", castle: "城", "castle-ruins": "城跡", ruins: "史跡", peak: "山",
  mountain: "山", cave: "洞窟", waterfall: "滝", beach: "海辺", island: "島", waterfront: "海辺", lighthouse: "灯台", lake: "湖",
  park: "公園", garden: "庭園", museum: "博物館", "art-museum": "美術館", gallery: "ギャラリー", architecture: "建築", onsen: "温泉",
  hotspring: "温泉", hot_spring: "温泉", viewpoint: "展望スポット", tower: "タワー", ferriswheel: "観覧車", theme_park: "テーマパーク",
  themepark: "テーマパーク", aquarium: "水族館", zoo: "動物園", market: "市場", street: "街歩き", scenery: "景勝地", attraction: "観光名所",
  christian: "教会",
};
const CUISINES: Record<string, string> = {
  sushi: "寿司", seafood: "海鮮", ramen: "ラーメン", noodles: "麺", yakiniku: "焼肉", steak: "ステーキ", cafe: "カフェ", italian: "イタリアン",
  japanese: "和食", restaurant: "レストラン", kushikatsu: "串カツ", akashiyaki: "明石焼き", "kyoto-cuisine": "京料理",
};
const SEASONS: Record<string, string> = { spring: "春", summer: "夏", autumn: "秋", winter: "冬", all: "一年中" };

/** null for a kind without a word of ours: better nothing than "yes" or "wayside_shrine". */
export const kindLabel = (kind?: string | null) => (kind ? KINDS[kind] ?? null : null);
export const cuisineLabel = (cuisine?: string | null) => CUISINES[cuisine ?? ""] ?? "飲食店";
export const seasonLabel = (season?: string | null) => (season ? SEASONS[season] ?? null : null);

export type Season = "spring" | "summer" | "autumn" | "winter";
export function currentSeason(now = new Date()): Season {
  const month = Number(new Intl.DateTimeFormat("en", { month: "numeric", timeZone: "Asia/Tokyo" }).format(now));
  return month < 3 || month === 12 ? "winter" : month < 6 ? "spring" : month < 9 ? "summer" : "autumn";
}
