// What kind of place it is, from the source's own word or, failing that, from its name.
export type Kind =
  | "temple" | "shrine" | "castle" | "mountain" | "waterfall" | "sea" | "lake" | "park" | "garden" | "museum"
  | "onsen" | "tower" | "wheel" | "aquarium" | "ruins" | "street" | "food" | "event";

const BY_SUBCATEGORY: Record<string, Kind> = {
  temple: "temple", buddhist: "temple", shrine: "shrine", shinto: "shrine", castle: "castle", "castle-ruins": "ruins",
  ruins: "ruins", peak: "mountain", mountain: "mountain", cave: "mountain", waterfall: "waterfall", beach: "sea",
  island: "sea", waterfront: "sea", lighthouse: "sea", lake: "lake", park: "park", garden: "garden", museum: "museum",
  "art-museum": "museum", gallery: "museum", architecture: "museum", onsen: "onsen", hotspring: "onsen", hot_spring: "onsen",
  viewpoint: "tower", tower: "tower", ferriswheel: "wheel", theme_park: "wheel", themepark: "wheel", aquarium: "aquarium",
  zoo: "park", market: "street", street: "street", scenery: "garden",
  camp: "park", sports: "park", ski: "mountain", worship: "museum", workshop: "museum", fishing: "sea", inn: "sea",
};
// Collected places often come with nothing but a name.
const BY_NAME: [RegExp, Kind][] = [
  [/水族館|海遊館/, "aquarium"], [/観覧車|遊園|パーク$|ランド$/, "wheel"], [/温泉|の湯$/, "onsen"], [/滝/, "waterfall"],
  [/神社|神宮|大社|八幡|天満宮|稲荷/, "shrine"], [/城跡|城址|遺跡|古墳/, "ruins"], [/城/, "castle"],
  [/美術館|博物館|図書館|科学館|資料館|ミュージアム/, "museum"], [/庭園|植物園|竹林|苑/, "garden"], [/公園|緑地/, "park"],
  [/展望|タワー|ハルカス|スカイビル/, "tower"], [/湖|池/, "lake"], [/浜|海|島|岬|港|大橋/, "sea"], [/寺(?=$|[（(）)・\s])|寺院|院(?=$|[（(])|観音|不動/, "temple"],
  [/山|岳|高原|峠/, "mountain"],
];
const BY_CATEGORY: Record<string, Kind> = { nature: "mountain", onsen: "onsen", culture: "museum", gourmet: "food", event: "event" };
const LABELS: Partial<Record<Kind, string>> = {
  temple: "寺院", shrine: "神社", castle: "城", ruins: "史跡", onsen: "温泉", waterfall: "滝", museum: "美術館・博物館", garden: "庭園",
  park: "公園", mountain: "山", lake: "湖・池", sea: "海辺", tower: "展望スポット", aquarium: "水族館", wheel: "遊園地",
};

const byName = (name: string) => BY_NAME.find(([re]) => re.test(name))?.[1];
export const kindFromName = (name: string) => LABELS[byName(name) ?? "street"] ?? null;
export const kindOf = ({ name, category, subcategory }: { name: string; category?: string | null; subcategory?: string | null }): Kind =>
  BY_SUBCATEGORY[subcategory ?? ""] ?? byName(name) ?? BY_CATEGORY[category ?? ""] ?? "street";
