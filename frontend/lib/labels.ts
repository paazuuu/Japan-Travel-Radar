// Values that sources deliver in English, in words for visitors.
const KINDS: Record<string, string> = {
  temple: "寺院", buddhist: "寺院", shrine: "神社", shinto: "神社", castle: "城", "castle-ruins": "城跡", ruins: "史跡", peak: "山",
  mountain: "山", cave: "洞窟", waterfall: "滝", beach: "海辺", island: "島", waterfront: "海辺", lighthouse: "灯台", lake: "湖",
  park: "公園", garden: "庭園", museum: "博物館", "art-museum": "美術館", gallery: "ギャラリー", architecture: "建築", onsen: "温泉",
  hotspring: "温泉", hot_spring: "温泉", viewpoint: "展望スポット", tower: "タワー", ferriswheel: "観覧車", theme_park: "テーマパーク",
  themepark: "テーマパーク", aquarium: "水族館", zoo: "動物園", market: "市場", street: "街歩き", scenery: "景勝地", attraction: "観光名所",
  christian: "教会", worship: "祈りの場", workshop: "体験施設", camp: "キャンプ場", ski: "スキー場", sports: "スポーツ施設", fishing: "釣り・漁の体験", inn: "宿",
};
export const CUISINES: Record<string, string> = {
  "kyoto-cuisine": "京料理・懐石", shojin: "精進料理", tofu: "湯豆腐・ゆば", unagi: "うなぎ", sushi: "寿司", seafood: "魚料理", tempura: "天ぷら",
  sukiyaki: "すき焼き・しゃぶしゃぶ", yakiniku: "焼肉", steak: "ステーキ・鉄板焼き", chicken: "鳥料理", soba: "そば", udon: "うどん", ramen: "ラーメン",
  noodles: "麺", okonomiyaki: "お好み焼き", takoyaki: "たこ焼き", akashiyaki: "明石焼き", kushikatsu: "串カツ", tonkatsu: "とんかつ",
  curry: "カレー", burger: "ハンバーガー", western: "洋食", italian: "イタリアン", chinese: "中華", asian: "アジア料理", japanese: "和食",
  izakaya: "居酒屋", cafe: "カフェ", sweets: "甘味", restaurant: "レストラン",
};
const SEASONS: Record<string, string> = { spring: "春", summer: "夏", autumn: "秋", winter: "冬", all: "一年中" };

/** null for a kind without a word of ours: better nothing than "yes" or "wayside_shrine". */
export const kindLabel = (kind?: string | null) => (kind ? KINDS[kind] ?? null : null);
export const cuisineLabel = (cuisine?: string | null) => CUISINES[cuisine ?? ""] ?? "飲食店";
export const seasonLabel = (season?: string | null) => (season ? SEASONS[season] ?? null : null);

/** 2027-01-02 as 2027年1月2日 */
export const day = (iso: string) => {
  const [y, m, d] = iso.split("-").map(Number);
  return `${y}年${m}月${d}日`;
};

export type Season = "spring" | "summer" | "autumn" | "winter";
export function currentSeason(now = new Date()): Season {
  const month = Number(new Intl.DateTimeFormat("en", { month: "numeric", timeZone: "Asia/Tokyo" }).format(now));
  return month < 3 || month === 12 ? "winter" : month < 6 ? "spring" : month < 9 ? "summer" : "autumn";
}
