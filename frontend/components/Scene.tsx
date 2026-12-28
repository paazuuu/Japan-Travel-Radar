import type { ReactNode } from "react";

/**
 * A small travel-poster picture for a place without a photo: what kind of place
 * it is decides the subject, its tags the season or the time of day.
 */

export type SceneKind =
  | "temple" | "shrine" | "castle" | "mountain" | "waterfall" | "sea" | "lake" | "park" | "garden" | "museum"
  | "onsen" | "tower" | "wheel" | "aquarium" | "ruins" | "street" | "food" | "sushi" | "grill" | "cafe" | "event";

type Palette = { sky: [string, string, string]; sun: string; far: string; mid: string; near: string; ink: string; wall: string };

const PALETTES = {
  day: { sky: ["#a9d3dc", "#c9e4e4", "#e9f2ea"], sun: "#fff7e0", far: "#93bdb4", mid: "#5b968b", near: "#2f6b64", ink: "#1d3f45", wall: "#fbf8ef" },
  dusk: { sky: ["#f0a07a", "#f6bf94", "#fbdfba"], sun: "#e4532f", far: "#cf8f86", mid: "#8d627a", near: "#4a4263", ink: "#2b2745", wall: "#fff3e2" },
  night: { sky: ["#14243f", "#1e3657", "#31527c"], sun: "#f6e9bd", far: "#2a466f", mid: "#1d3457", near: "#101f38", ink: "#0a1526", wall: "#f3d98f" },
  spring: { sky: ["#f3c9d3", "#f8dde1", "#fdf0ec"], sun: "#fffaf5", far: "#cfb9cf", mid: "#9cb48f", near: "#5d8a6c", ink: "#4a3b52", wall: "#fffaf5" },
  autumn: { sky: ["#efc27f", "#f5d6a0", "#fbecca"], sun: "#dd5128", far: "#d7985b", mid: "#b9582f", near: "#70322b", ink: "#421f22", wall: "#fff4dc" },
  sea: { sky: ["#b5dcea", "#d3eaf0", "#f2f5ea"], sun: "#ffd27a", far: "#86b8cf", mid: "#3f86aa", near: "#1e5c84", ink: "#143c57", wall: "#fdf9ee" },
  winter: { sky: ["#b9cddd", "#d2dfe9", "#eef2f5"], sun: "#ffffff", far: "#a9bfd1", mid: "#7894ac", near: "#46627b", ink: "#22384b", wall: "#fbfcfd" },
} satisfies Record<string, Palette>;
type PaletteName = keyof typeof PALETTES;

const BY_SUBCATEGORY: Record<string, SceneKind> = {
  temple: "temple", buddhist: "temple", shrine: "shrine", shinto: "shrine", castle: "castle", "castle-ruins": "ruins",
  ruins: "ruins", peak: "mountain", mountain: "mountain", cave: "mountain", waterfall: "waterfall", beach: "sea",
  island: "sea", waterfront: "sea", lighthouse: "sea", lake: "lake", park: "park", garden: "garden", museum: "museum",
  "art-museum": "museum", gallery: "museum", architecture: "museum", onsen: "onsen", hotspring: "onsen", hot_spring: "onsen",
  viewpoint: "tower", tower: "tower", ferriswheel: "wheel", theme_park: "wheel", themepark: "wheel", aquarium: "aquarium",
  zoo: "park", market: "street", street: "street", scenery: "garden",
};
// Collected places often come with nothing but a name.
const BY_NAME: [RegExp, SceneKind][] = [
  [/水族館|海遊館/, "aquarium"], [/観覧車|遊園|パーク$|ランド$/, "wheel"], [/温泉|の湯$/, "onsen"], [/滝/, "waterfall"],
  [/神社|神宮|大社|八幡|天満宮|稲荷/, "shrine"], [/城跡|城址|遺跡|古墳/, "ruins"], [/城/, "castle"],
  [/美術館|博物館|図書館|科学館|資料館|ミュージアム/, "museum"], [/庭園|植物園|竹林|苑/, "garden"], [/公園|緑地/, "park"],
  [/展望|タワー|ハルカス|スカイビル/, "tower"], [/湖|池/, "lake"], [/浜|海|島|岬|港|大橋/, "sea"], [/寺(?=$|[（(）)・\s])|寺院|院(?=$|[（(])|観音|不動/, "temple"],
  [/山|岳|高原|峠/, "mountain"],
];
const BY_CATEGORY: Record<string, SceneKind> = { nature: "mountain", onsen: "onsen", culture: "museum", gourmet: "food", event: "event" };

export interface SceneFacts {
  name: string;
  category?: string | null;
  subcategory?: string | null;
  tags?: string[];
}

const NAME_LABELS: Partial<Record<SceneKind, string>> = {
  temple: "寺院", shrine: "神社", castle: "城", ruins: "史跡", onsen: "温泉", waterfall: "滝", museum: "美術館・博物館", garden: "庭園",
  park: "公園", mountain: "山", lake: "湖・池", sea: "海辺", tower: "展望スポット", aquarium: "水族館", wheel: "遊園地",
};
/** What the name says the place is, for those that come without a kind. */
export const kindFromName = (name: string) => NAME_LABELS[BY_NAME.find(([re]) => re.test(name))?.[1] ?? "street"] ?? null;

export function foodKind(cuisine?: string | null): SceneKind {
  if (/sushi|seafood|fish/.test(cuisine ?? "")) return "sushi";
  if (/steak|yakiniku|kushi|barbecue|meat|burger/.test(cuisine ?? "")) return "grill";
  return /cafe|coffee|tea|dessert/.test(cuisine ?? "") ? "cafe" : "food";
}

export function sceneKind({ name, category, subcategory }: SceneFacts): SceneKind {
  return BY_SUBCATEGORY[subcategory ?? ""] ?? BY_NAME.find(([re]) => re.test(name))?.[1] ?? BY_CATEGORY[category ?? ""] ?? "street";
}

function hash(text: string): number {
  let h = 0;
  for (const ch of text) h = (h * 31 + ch.codePointAt(0)!) >>> 0;
  return h;
}

function pickPalette(kind: SceneKind, tags: string[], seed: number): PaletteName {
  // Several may fit; the name decides, so that a page of maples is not all one colour.
  const fit: PaletteName[] = [];
  if (tags.includes("夜景")) fit.push("night");
  if (tags.includes("紅葉")) fit.push("autumn");
  if (tags.includes("桜") || tags.includes("花")) fit.push("spring");
  if (!fit.length) {
    if (kind === "aquarium") fit.push("sea");
    else if (kind === "sea" || kind === "lake") fit.push("sea", "dusk", "sea");
    else if (kind === "onsen") fit.push("winter", "dusk", "night");
    else if (kind === "waterfall" || kind === "park" || kind === "garden") fit.push("day", "sea", "day");
    else if (kind === "event") fit.push("night");
    else fit.push("day", "dusk", "winter", "sea", "autumn");
  }
  return fit[seed % fit.length];
}

/** Three hills whose crests shift with the name. */
function hills(p: Palette, s: number, base = 0): ReactNode {
  const a = (s % 60) - 30, b = ((s >> 4) % 60) - 30;
  return (
    <>
      <path d={`M0 ${205 + base} Q${90 + a} ${128 + base} 190 ${196 + base} T400 ${178 + base} V300 H0Z`} fill={p.far} />
      <path d={`M0 ${232 + base} Q${120 + b} ${182 + base} 235 ${226 + base} T400 ${212 + base} V300 H0Z`} fill={p.mid} />
    </>
  );
}

const ground = (p: Palette, y = 252) => <path d={`M0 ${y} Q200 ${y - 16} 400 ${y} V300 H0Z`} fill={p.near} />;
const VERMILION = "#d9482b";

function roof(cx: number, y: number, half: number, h: number, fill: string) {
  // Eaves that turn up at the ends.
  return <path d={`M${cx - half} ${y} q${half * 0.18} ${-h * 0.15} ${half * 0.62} ${-h} h${half * 0.76} q${half * 0.44} ${h * 0.85} ${half * 0.62} ${h} l-6 5 H${cx - half + 6}Z`} fill={fill} />;
}

function trees(p: Palette, spots: [number, number, number][], fill = p.near): ReactNode {
  return spots.map(([x, y, r], i) => (
    <g key={i}>
      <rect x={x - 2.5} y={y} width={5} height={r * 1.3} fill={p.ink} />
      <circle cx={x} cy={y} r={r} fill={fill} /><circle cx={x - r * 0.6} cy={y + r * 0.35} r={r * 0.7} fill={fill} />
      <circle cx={x + r * 0.65} cy={y + r * 0.3} r={r * 0.72} fill={fill} />
    </g>
  ));
}

const SUBJECTS: Record<SceneKind, (p: Palette, s: number) => ReactNode> = {
  temple: (p, s) => {
    if (s % 5 < 2) {  // a main hall instead of the pagoda
      return (
        <>
          {hills(p, s)}
          {trees(p, [[52, 178, 36], [350, 172, 42]], p.mid)}
          <rect x={104} y={166} width={192} height={72} fill={p.wall} />
          {[112, 146, 180, 212, 246, 280].map((x) => <rect key={x} x={x} y={166} width={8} height={72} fill={p.ink} opacity={0.8} />)}
          <rect x={186} y={180} width={28} height={58} fill={p.ink} opacity={0.55} />
          <path d="M56 170 q34 -10 72 -78 h144 q38 68 72 78 l-8 6 H64Z" fill={p.ink} /><rect x={120} y={84} width={160} height={11} rx={3} fill={p.near} />
          <rect x={88} y={236} width={224} height={12} fill={p.mid} /><path d="M164 248 h72 l14 26 h-100z" fill={p.wall} opacity={0.85} />
          <path d="M166 256 h68 M160 265 h80" stroke={p.near} strokeWidth={3} />
          <path d="M0 262 Q90 246 160 268 L150 300 H0Z M400 262 Q310 246 240 268 L250 300 H400Z" fill={p.near} />
          <path d="M150 274 H250 L258 300 H142Z" fill={p.far} />
        </>
      );
    }
    const x = 200 + (s % 80) - 40;
    return (
      <>
        {hills(p, s)}
        <rect x={x - 1.5} y={62} width={3} height={34} fill={p.ink} />
        {[0, 1, 2].map((i) => (
          <g key={i}>
            <rect x={x - 22 - i * 7} y={104 + i * 46} width={44 + i * 14} height={32} fill={p.wall} />
            <rect x={x - 4} y={108 + i * 46} width={8} height={28} fill={p.ink} opacity={0.55} />
            {roof(x, 106 + i * 46, 50 + i * 11, 18, p.ink)}
          </g>
        ))}
        {ground(p, 246)}
        {trees(p, [[x - 105, 226, 22], [x + 108, 220, 27]], p.mid)}
      </>
    );
  },
  shrine: (p, s) => s % 5 < 2 ? (  // rows of gates climbing a hill
    <>
      {hills(p, s, -20)}
      <path d="M0 300 V236 Q180 210 400 160 V300Z" fill={p.near} />
      {[[300, 104, 0.42], [252, 118, 0.55], [196, 136, 0.72], [126, 160, 0.95]].map(([x, y, k]) => (
        <g key={x} transform={`translate(${x} ${y}) scale(${k})`}>
          <path d="M-62 0 Q0 8 62 0 L59 13 Q0 20 -59 13Z" fill={p.ink} /><rect x={-54} y={13} width={108} height={8} fill={VERMILION} />
          <rect x={-44} y={34} width={88} height={8} fill={VERMILION} />
          <path d="M-40 20 h11 l2 122 h-15z M29 20 h11 l2 122 h-15z" fill={VERMILION} /><path d="M-43 134 h17 v9 h-17z M26 134 h17 v9 h-17z" fill={p.ink} />
        </g>
      ))}
      {trees(p, [[36, 184, 30], [366, 124, 34]], p.mid)}
    </>
  ) : (
    <>
      {hills(p, s)}
      {ground(p, 246)}
      <path d="M176 300 L190 240 H210 L224 300Z" fill={p.wall} opacity={0.75} />
      <path d="M96 92 Q200 108 304 92 L300 112 Q200 124 100 112Z" fill={p.ink} />
      <path d="M106 111 Q200 122 294 111 L292 122 Q200 132 108 122Z" fill={VERMILION} />
      <rect x={118} y={146} width={164} height={12} fill={VERMILION} />
      <rect x={194} y={124} width={12} height={24} fill={VERMILION} />
      <path d="M130 124 h15 l5 142 h-22z M255 124 h15 l2 142 h-22z" fill={VERMILION} />
      <path d="M127 254 h24 v14 h-24z M249 254 h24 v14 h-24z" fill={p.ink} />
    </>
  ),
  castle: (p, s) => (
    <>
      {hills(p, s)}
      <path d="M96 268 L122 206 H278 L304 268Z" fill={p.mid} /><path d="M96 268 L122 206 H278 L304 268Z" fill={p.ink} opacity={0.35} />
      {[[150, 164, 100, 44, 78], [164, 122, 72, 36, 60], [176, 86, 48, 32, 44]].map(([x, y, w, h, half], i) => (
        <g key={i}>
          <rect x={x} y={y} width={w} height={h} fill={p.wall} />
          {Array.from({ length: Math.floor(w / 22) }, (_, k) => (
            <rect key={k} x={x + 9 + k * 22} y={y + 13} width={8} height={11} fill={p.ink} opacity={0.6} />
          ))}
          {roof(200, y + 4, half, 18, p.ink)}
        </g>
      ))}
      <path d="M176 66 l-7 -9 9 3z M224 66 l7 -9 -9 3z" fill="#e2b13c" />
      {ground(p, 262)}
    </>
  ),
  mountain: (p, s) => {
    const x = 200 + (s % 90) - 45;
    return (
      <>
        <path d={`M${x - 190} 262 Q${x - 60} 214 ${x - 26} 84 Q${x} 72 ${x + 26} 84 Q${x + 60} 214 ${x + 190} 262Z`} fill={p.mid} />
        <path d={`M${x - 46} 142 Q${x - 32} 112 ${x - 26} 84 Q${x} 72 ${x + 26} 84 Q${x + 32} 112 ${x + 46} 142 l-16 -10 -12 16 -16 -14 -14 15 -13 -15z`} fill={p.wall} />
        <path d="M0 224 Q80 186 170 226 T400 210 V300 H0Z" fill={p.near} opacity={0.8} />
        {ground(p, 256)}
        {[28, 62, 330, 366].map((tx, i) => <path key={tx} d={`M${tx} ${206 + (i % 2) * 8} l17 52 h-34z`} fill={p.ink} />)}
      </>
    );
  },
  waterfall: (p, s) => (
    <>
      {hills(p, s, -34)}
      <path d="M0 96 Q70 70 150 92 L166 262 H0Z M400 84 Q320 66 246 92 L232 262 H400Z" fill={p.near} />
      <path d="M150 92 Q200 82 246 92 L236 256 H162Z" fill={p.wall} />
      <path d="M172 92 l4 160 M196 88 l1 166 M222 90 l-3 164" stroke={p.far} strokeWidth={4} fill="none" />
      <path d="M60 300 Q200 232 340 300Z" fill={p.far} /><ellipse cx={200} cy={258} rx={62} ry={11} fill={p.wall} />
      {trees(p, [[62, 92, 24], [338, 84, 26]], p.mid)}
    </>
  ),
  sea: (p, s) => {
    const x = 110 + (s % 180);
    return (
      <>
        <path d={`M${x + 70} 196 q34 -46 78 -30 q40 -22 74 30z`} fill={p.far} />
        <rect y={194} width={400} height={106} fill={p.mid} />
        {[212, 236, 262].map((y, i) => (
          <path key={y} d={`M${-20 - i * 14} ${y} q20 -9 40 0 t40 0 40 0 40 0 40 0 40 0 40 0 40 0 40 0 40 0 40 0`} stroke={i === 2 ? p.wall : p.far} strokeWidth={3.5} fill="none" opacity={0.75} />
        ))}
        <path d={`M${x} 118 v84 h-46z M${x + 6} 134 l34 68 h-34z`} fill={p.wall} />
        <path d={`M${x - 52} 208 h104 l-16 20 h-70z`} fill={VERMILION} />
        <path d="M0 278 Q120 256 400 284 V300 H0Z" fill={p.near} />
      </>
    );
  },
  lake: (p, s) => (
    <>
      {hills(p, s, -22)}
      <path d="M0 216 Q200 200 400 216 V300 H0Z" fill={p.far} />
      {[232, 250, 270].map((y, i) => <path key={y} d={`M${70 + i * 40} ${y} h${150 - i * 20} M${270 - i * 30} ${y + 7} h70`} stroke={p.wall} strokeWidth={3} opacity={0.7} />)}
      <path d="M300 300 q-4 -60 6 -84 M318 300 q2 -52 12 -72 M340 300 q0 -44 -8 -66" stroke={p.near} strokeWidth={4} fill="none" />
      {trees(p, [[44, 194, 26], [92, 202, 18]])}
    </>
  ),
  park: (p, s) => (
    <>
      {hills(p, s)}
      {ground(p, 240)}
      <path d="M150 300 Q196 262 178 236 h26 Q226 266 214 300Z" fill={p.wall} opacity={0.8} />
      {trees(p, [[84, 178, 38], [306, 170, 44], [246, 214, 22]], p.mid)}
      <path d="M112 256 h54 M118 256 v14 M160 256 v14 M112 244 h54" stroke={p.wall} strokeWidth={4} />
    </>
  ),
  garden: (p, s) => (
    <>
      {hills(p, s)}
      <path d="M0 236 Q200 218 400 236 V300 H0Z" fill={p.far} />
      <path d="M96 252 Q200 164 304 252" stroke={VERMILION} strokeWidth={11} fill="none" />
      <path d="M96 232 Q200 144 304 232" stroke={VERMILION} strokeWidth={5} fill="none" />
      {[120, 150, 180, 220, 250, 280].map((x) => <path key={x} d={`M${x} ${236 - Math.sin(((x - 96) / 208) * Math.PI) * 50} v18`} stroke={VERMILION} strokeWidth={5} />)}
      <path d="M0 262 Q70 236 120 300 H0Z M400 258 Q330 238 286 300 H400Z" fill={p.near} />
      {trees(p, [[42, 208, 32], [358, 200, 36]], p.mid)}
      <ellipse cx={186} cy={282} rx={17} ry={4} fill={p.wall} opacity={0.8} /><ellipse cx={230} cy={272} rx={13} ry={3} fill={p.wall} opacity={0.8} />
    </>
  ),
  museum: (p, s) => s % 2 ? (  // a modern building of glass
    <>
      <Skyline p={p} s={s} />
      <path d="M70 134 H262 V252 H70Z" fill={p.wall} /><path d="M262 166 H338 V252 H262Z" fill={p.ink} />
      <path d="M58 122 H274 V136 H58Z" fill={p.ink} /><path d="M86 152 H206 V252 H86Z" fill={p.mid} />
      <path d="M116 152 V252 M146 152 V252 M176 152 V252 M86 200 H206" stroke={p.wall} strokeWidth={3} />
      <path d="M278 184 h44 v26 h-44z" fill={VERMILION} /><rect x={224} y={206} width={24} height={46} fill={p.ink} opacity={0.7} />
      {ground(p, 262)}
      {trees(p, [[40, 222, 22], [366, 220, 25]], p.mid)}
    </>
  ) : (
    <>
      {hills(p, s)}
      <path d="M84 146 L200 96 L316 146Z" fill={p.ink} />
      <rect x={96} y={146} width={208} height={108} fill={p.wall} />
      {[110, 144, 178, 212, 246, 280].map((x) => <rect key={x} x={x} y={158} width={12} height={84} fill={p.mid} opacity={0.85} />)}
      <rect x={84} y={242} width={232} height={9} fill={p.ink} /><rect x={70} y={251} width={260} height={9} fill={p.near} />
      <circle cx={200} cy={128} r={9} fill={p.wall} />
      {ground(p, 266)}
      {trees(p, [[44, 230, 20], [358, 226, 23]], p.mid)}
    </>
  ),
  onsen: (p, s) => s % 5 < 3 ? (  // a bathhouse with its curtain, steam over the roof
    <>
      {hills(p, s, -26)}
      {[150, 206, 262].map((x, i) => <path key={x} d={`M${x} ${92 - (i % 2) * 6} q-11 -15 0 -29 t0 -29`} stroke={p.wall} strokeWidth={8} strokeLinecap="round" fill="none" opacity={0.92} />)}
      {trees(p, [[44, 186, 34], [360, 182, 38]], p.near)}
      <rect x={96} y={164} width={208} height={90} fill={p.wall} />{roof(200, 172, 134, 34, p.ink)}{roof(200, 124, 74, 24, p.ink)}<rect x={160} y={124} width={80} height={16} fill={p.wall} />
      <path d="M108 182 h40 v40 h-40z M252 182 h40 v40 h-40z" fill="#f0bd62" /><path d="M128 182 v40 M108 202 h40 M272 182 v40 M252 202 h40" stroke={p.ink} strokeWidth={3} />
      <rect x={164} y={180} width={72} height={74} fill={p.ink} opacity={0.75} />
      <path d="M160 180 h80 v32 h-17 v-6 h-3 v6 h-18 v-6 h-3 v6 h-18 v-6 h-3 v6 h-18z" fill={VERMILION} />
      <path d="M192 199 q0 6 8 6 t8 -6 M196 197 v-9 M200 197 v-11 M204 197 v-9" stroke="#fff" strokeWidth={2} fill="none" strokeLinecap="round" />
      {ground(p, 262)}
    </>
  ) : (
    <>
      {hills(p, s, -12)}
      <path d="M0 238 Q60 206 110 232 Q200 210 292 232 Q344 204 400 236 V300 H0Z" fill={p.near} />
      <ellipse cx={200} cy={256} rx={124} ry={27} fill={p.wall} /><ellipse cx={200} cy={259} rx={112} ry={21} fill={p.far} />
      {[158, 200, 242].map((x, i) => (
        <path key={x} d={`M${x} ${232 - (i % 2) * 8} q-17 -22 0 -42 t0 -42 t0 -34`} stroke={p.wall} strokeWidth={9} strokeLinecap="round" fill="none" opacity={0.92} />
      ))}
      {[[96, 262, 20], [304, 264, 24], [130, 282, 15], [272, 284, 16]].map(([x, y, r]) => <ellipse key={x} cx={x} cy={y} rx={r} ry={r * 0.62} fill={p.ink} />)}
    </>
  ),
  tower: (p, s) => (
    <>
      <Skyline p={p} s={s} />
      <path d="M200 44 v26 M184 252 L195 110 M216 252 L205 110" stroke={VERMILION} strokeWidth={7} />
      <path d="M152 262 Q186 200 193 92 h14 Q214 200 248 262 h-22 Q202 214 174 262Z" fill={VERMILION} />
      <rect x={176} y={92} width={48} height={18} rx={4} fill={p.wall} /><rect x={170} y={106} width={60} height={7} fill={p.ink} />
      <rect x={166} y={180} width={68} height={12} fill={p.wall} />
      {ground(p, 268)}
    </>
  ),
  wheel: (p, s) => (
    <>
      <Skyline p={p} s={s} />
      <circle cx={200} cy={148} r={84} fill="none" stroke={p.ink} strokeWidth={6} /><circle cx={200} cy={148} r={70} fill="none" stroke={p.ink} strokeWidth={2} />
      {Array.from({ length: 12 }, (_, i) => {
        const a = (i * Math.PI) / 6, x = 200 + Math.cos(a) * 84, y = 148 + Math.sin(a) * 84;
        return <g key={i}><path d={`M200 148 L${x.toFixed(1)} ${y.toFixed(1)}`} stroke={p.ink} strokeWidth={2} /><rect x={+(x - 8).toFixed(1)} y={+(y - 5).toFixed(1)} width={16} height={15} rx={5} fill={i % 2 ? VERMILION : p.wall} /></g>;
      })}
      <path d="M200 148 L152 268 M200 148 L248 268" stroke={p.ink} strokeWidth={8} />
      {ground(p, 262)}
    </>
  ),
  aquarium: (p) => (
    <>
      <rect width={400} height={300} fill={p.near} /><path d="M0 0 H400 V52 Q340 74 280 54 T160 56 T0 50Z" fill={p.mid} />
      {[60, 170, 300].map((x) => <path key={x} d={`M${x} 0 h34 l34 300 h-74z`} fill={p.wall} opacity={0.07} />)}
      <path d="M84 156 Q150 84 262 132 Q288 142 304 160 l40 -28 q-8 34 2 64 l-42 -24 Q250 214 176 204 Q112 196 84 156Z" fill={p.wall} />
      <path d="M96 166 Q176 214 296 170 Q246 216 176 204 Q120 196 96 166Z" fill={p.far} /><circle cx={122} cy={148} r={5} fill={p.ink} />
      {[[60, 84, 6], [74, 62, 4], [340, 236, 7], [352, 212, 4]].map(([x, y, r]) => <circle key={x} cx={x} cy={y} r={r} fill="none" stroke={p.wall} strokeWidth={2.5} opacity={0.8} />)}
      <path d="M0 278 Q200 250 400 280 V300 H0Z" fill={p.ink} /><path d="M52 284 q-14 -30 2 -56 q14 -24 0 -44 M78 286 q14 -26 0 -48" stroke={p.mid} strokeWidth={9} fill="none" strokeLinecap="round" />
    </>
  ),
  ruins: (p, s) => (
    <>
      {hills(p, s)}
      {ground(p, 240)}
      <path d="M58 262 L82 188 H214 L228 214 H318 L340 262Z" fill={p.mid} /><path d="M58 262 L82 188 H214 L228 214 H318 L340 262Z" fill={p.ink} opacity={0.4} />
      <path d="M76 208 h138 M68 232 h260 M108 188 v20 M150 188 v20 M188 188 v20 M92 208 v24 M132 208 v24 M174 208 v24 M216 208 v24 M262 214 v18 M300 214 v18 M112 232 v30 M156 232 v30 M200 232 v30 M244 232 v30 M288 232 v30" stroke={p.wall} strokeWidth={2.5} opacity={0.55} />
      {trees(p, [[250, 170, 34], [118, 166, 21]])}
    </>
  ),
  street: (p, s) => (
    <>
      <Skyline p={p} s={s} />
      {[[18, 176, 112], [138, 190, 96], [242, 170, 136]].map(([x, y, w], i) => (
        <g key={x}>
          <rect x={x + 8} y={y} width={w - 16} height={100} fill={p.wall} />{roof(x + w / 2, y + 4, w / 2, 24, p.ink)}
          <path d={`M${x + 8} ${y + 44} h${w - 16} l7 12 h${-w + 2}z`} fill={i === 1 ? VERMILION : p.near} />
          <rect x={x + w / 2 - 13} y={y + 58} width={26} height={42} fill={p.ink} opacity={0.75} />
          <circle cx={x + 24} cy={y + 68} r={8} fill={VERMILION} />
        </g>
      ))}
      {ground(p, 270)}
    </>
  ),
  sushi: (p) => (
    <>
      <rect y={196} width={400} height={104} fill={p.near} /><path d="M44 210 H356 L340 232 H60Z" fill="#c99257" /><path d="M78 232 h20 v14 h-20z M302 232 h20 v14 h-20z" fill="#9c6a37" />
      {[[112, "#ef7d57"], [200, "#d8443a"], [288, "#f3b13f"]].map(([x, c]) => (
        <g key={x} transform={`translate(${x} 0)`}>
          <rect x={-34} y={170} width={68} height={38} rx={17} fill="#fdf9ee" /><path d="M-40 184 Q-34 142 0 144 Q36 142 40 184 Q0 170 -40 184Z" fill={c as string} />
          <path d="M-20 156 l8 16 M-2 151 l5 17 M16 153 l4 16" stroke="#fff" strokeWidth={3} opacity={0.55} strokeLinecap="round" />
        </g>
      ))}
      <path d="M70 96 L330 66 M74 110 L334 82" stroke={p.ink} strokeWidth={6} strokeLinecap="round" />
    </>
  ),
  grill: (p) => (
    <>
      <rect y={204} width={400} height={96} fill={p.near} /><ellipse cx={200} cy={206} rx={142} ry={36} fill={p.ink} /><ellipse cx={200} cy={200} rx={122} ry={27} fill="#5b5550" />
      <path d="M118 190 Q128 142 196 150 Q276 142 284 184 Q284 212 210 212 Q124 214 118 190Z" fill="#a8432f" /><path d="M128 184 Q140 150 196 158 Q268 152 274 182 Q240 172 200 176 Q160 176 128 184Z" fill="#c9654a" />
      <path d="M158 160 l16 42 M198 158 l12 46 M236 160 l10 38" stroke="#6f2618" strokeWidth={6} strokeLinecap="round" />
      {[150, 200, 250].map((x, i) => <path key={x} d={`M${x} ${130 - (i % 2) * 8} q-12 -14 0 -28 t0 -28`} stroke={p.wall} strokeWidth={6} fill="none" strokeLinecap="round" opacity={0.9} />)}
    </>
  ),
  cafe: (p) => (
    <>
      <rect y={214} width={400} height={86} fill={p.near} /><ellipse cx={196} cy={232} rx={116} ry={18} fill={p.wall} /><path d="M118 132 H268 Q268 226 220 230 H166 Q118 226 118 132Z" fill={VERMILION} />
      <path d="M266 148 q46 -4 40 32 q-8 32 -50 26" stroke={VERMILION} strokeWidth={13} fill="none" /><ellipse cx={193} cy={133} rx={75} ry={15} fill="#5a3424" /><path d="M172 132 q10 -9 20 -1 q12 -8 20 2 q-8 9 -20 8 q-14 0 -20 -9z" fill="#f2dcc0" />
      {[166, 200, 232].map((x, i) => <path key={x} d={`M${x} ${108 - (i % 2) * 8} q-11 -13 0 -26 t0 -26`} stroke={p.wall} strokeWidth={6} fill="none" strokeLinecap="round" opacity={0.9} />)}
    </>
  ),
  food: (p) => (
    <>
      <rect y={214} width={400} height={86} fill={p.near} />
      <path d="M96 150 H304 Q300 236 236 246 H164 Q100 236 96 150Z" fill={VERMILION} /><ellipse cx={200} cy={150} rx={104} ry={21} fill={p.ink} />
      <ellipse cx={200} cy={150} rx={92} ry={15} fill="#f0c878" /><circle cx={172} cy={147} r={12} fill={p.wall} /><circle cx={172} cy={147} r={5} fill="#e9963a" />
      <path d="M212 146 h34 l-6 8 h-32z" fill={p.near} /><path d="M160 246 h80 v10 h-80z" fill={p.ink} />
      <path d="M244 142 L336 56 M256 146 L350 66" stroke={p.ink} strokeWidth={6} strokeLinecap="round" />
      {[166, 200].map((x, i) => <path key={x} d={`M${x} ${118 - i * 6} q-12 -14 0 -28 t0 -28`} stroke={p.wall} strokeWidth={6} fill="none" strokeLinecap="round" opacity={0.9} />)}
    </>
  ),
  event: (p, s) => (
    <>
      {([[112, 82, 48, VERMILION], [286, 104, 58, "#f0b94a"], [206, 58, 30, p.wall]] as const).map(([cx, cy, r, c]) => (
        <g key={cx} stroke={c} strokeWidth={3.5} strokeLinecap="round">
          {Array.from({ length: 14 }, (_, i) => {
            const a = (i * Math.PI) / 7;
            return <path key={i} d={`M${(cx + Math.cos(a) * r * 0.35).toFixed(1)} ${(cy + Math.sin(a) * r * 0.35).toFixed(1)} L${(cx + Math.cos(a) * r).toFixed(1)} ${(cy + Math.sin(a) * r).toFixed(1)}`} />;
          })}
        </g>
      ))}
      {hills(p, s, 18)}
      <path d="M0 204 Q200 236 400 204" stroke={p.ink} strokeWidth={3} fill="none" />
      {[48, 124, 200, 276, 352].map((x, i) => (
        <g key={x}><rect x={x - 15} y={218 + (i % 2 ? 5 : i === 2 ? 8 : -2)} width={30} height={38} rx={12} fill={i % 2 ? p.wall : VERMILION} /><rect x={x - 10} y={214 + (i % 2 ? 5 : i === 2 ? 8 : -2)} width={20} height={5} fill={p.ink} /></g>
      ))}
      <path d="M0 280 H400 V300 H0Z" fill={p.ink} />
    </>
  ),
};

function Skyline({ p, s }: { p: Palette; s: number }) {
  const h = (i: number) => 30 + ((s >> (i * 2)) % 7) * 11;
  return (
    <>
      <path d={`M0 300 V${230 - h(0)} h44 V${230 - h(1)} h38 V${230 - h(2)} h50 V${230 - h(3)} h40 V${230 - h(4)} h48 V${230 - h(5)} h42 V${230 - h(6)} h52 V${230 - h(7)} h40 V${230 - h(8)} h46 V300Z`} fill={p.far} />
      <path d={`M0 300 V${250 - h(5)} h60 V${250 - h(3)} h52 V${250 - h(1)} h70 V${250 - h(6)} h58 V${250 - h(2)} h66 V${250 - h(4)} h94 V300Z`} fill={p.mid} />
    </>
  );
}

function Extras({ name, p, s }: { name: PaletteName; p: Palette; s: number }) {
  // Spread over the sky, a little out of line each.
  const shift = s % 97;
  const dots = Array.from({ length: name === "night" ? 16 : 13 }, (_, i) => [
    (i * 149 + shift * 7) % 400, (i * 83 + shift * 3 + ((i * i * 17) % 40)) % (name === "night" ? 120 : 250),
  ]);
  if (name === "night") return <>{dots.map(([x, y], i) => <circle key={i} cx={x} cy={y} r={i % 3 ? 1.3 : 2.1} fill={p.wall} opacity={0.85} />)}</>;
  if (name === "spring") return <>{dots.map(([x, y], i) => <ellipse key={i} cx={x} cy={y} rx={4.6} ry={3} transform={`rotate(${i * 40} ${x} ${y})`} fill={i % 2 ? "#e98ba0" : "#fff"} opacity={0.9} />)}</>;
  if (name === "autumn") return <>{dots.map(([x, y], i) => <path key={i} transform={`translate(${x} ${y}) rotate(${i * 50})`} d="M0 -7 L2 -2 7 -2 3 1 4 7 0 3 -4 7 -3 1 -7 -2 -2 -2Z" fill={i % 2 ? "#dd5128" : "#e9a03a"} />)}</>;
  if (name === "winter") return <>{dots.map(([x, y], i) => <circle key={i} cx={x} cy={y} r={i % 3 ? 2 : 3.2} fill="#fff" opacity={0.95} />)}</>;
  return null;
}

export function Scene({ kind, palette, className, ...facts }: SceneFacts & { kind?: SceneKind; palette?: PaletteName; className?: string }) {
  const subject = kind ?? sceneKind(facts);
  const s = hash(facts.name);
  const mood = palette ?? pickPalette(subject, facts.tags ?? [], s);
  const p = PALETTES[mood];
  return (
    <svg className={className} viewBox="0 0 400 300" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
      <rect width={400} height={300} fill={p.sky[2]} />
      <path d="M0 0 H400 V118 Q300 136 200 118 T0 122Z" fill={p.sky[1]} /><path d="M0 0 H400 V58 Q280 74 180 56 T0 62Z" fill={p.sky[0]} />
      <circle cx={70 + ((s >> 3) % 5) * 65} cy={mood === "night" ? 58 : 84} r={mood === "night" ? 22 : 32} fill={p.sun} />
      {/* Mirrored now and then, so that neighbours differ. */}
      {(s >> 6) % 2 ? <g transform="matrix(-1 0 0 1 400 0)">{SUBJECTS[subject](p, s)}</g> : SUBJECTS[subject](p, s)}
      <Extras name={mood} p={p} s={s} />
    </svg>
  );
}
