import { currentSeason, type Season } from "../lib/labels";

const LOOKS: Record<Season, { sky: [string, string, string]; sun: string; hills: [string, string, string]; water: string; shine: string; ink: string }> = {
  spring: { sky: ["#f6cdd6", "#fae0e3", "#fdf3ef"], sun: "#ffffff", hills: ["#d9c3d5", "#b3b9b4", "#7fa287"], water: "#cfdfe0", shine: "#ffffff", ink: "#3e6a57" },
  summer: { sky: ["#a5d6e6", "#c8e7ee", "#eef6ef"], sun: "#ffd98f", hills: ["#a3cdcd", "#6faaa3", "#35796f"], water: "#8fc6d8", shine: "#f4fbf8", ink: "#1f5a55" },
  autumn: { sky: ["#f4c98b", "#f8dcae", "#fdf0d6"], sun: "#e4532f", hills: ["#e0ab74", "#c9713f", "#8f3f2c"], water: "#eccfa2", shine: "#fff6e2", ink: "#5f2a26" },
  winter: { sky: ["#bfd3e2", "#d7e3ec", "#f1f5f7"], sun: "#ffffff", hills: ["#bccfdd", "#8faabf", "#587a95"], water: "#cbdbe6", shine: "#ffffff", ink: "#33536d" },
};
const RED = "#cf3f22";

/** Lake Biwa with a gate standing in the water, in the colours of the season. */
export function HeroArt() {
  const season = currentSeason();
  const c = LOOKS[season];
  const art = (
    <>
      <rect width={1440} height={560} fill={c.sky[2]} />
      <path d="M0 0 H1440 V236 Q1160 286 860 238 T320 250 T0 232Z" fill={c.sky[1]} />
      <path d="M0 0 H1440 V112 Q1180 158 880 114 T330 122 T0 104Z" fill={c.sky[0]} />
      <circle cx={1010} cy={170} r={74} fill={c.sun} />
      <path d="M0 392 L150 300 L262 356 L470 236 L640 344 L790 286 L930 358 L1110 254 L1262 344 L1440 276 V440 H0Z" fill={c.hills[0]} />
      {season === "winter" && <path d="M470 236 L420 265 L446 262 L464 278 L486 258 L520 268Z M1110 254 L1064 280 L1090 276 L1108 292 L1130 272 L1158 283Z" fill="#fff" />}
      <path d="M0 414 Q170 338 350 396 T720 388 T1080 392 T1440 366 V450 H0Z" fill={c.hills[1]} />
      <rect y={424} width={1440} height={136} fill={c.water} />
      {[[60, 446, 220], [420, 440, 130], [660, 458, 260], [1240, 450, 170], [180, 480, 150], [500, 498, 240], [900, 516, 180], [1160, 488, 90], [40, 530, 200], [720, 540, 120]].map(([x, y, w]) => (
        <rect key={`${x}-${y}`} x={x} y={y} width={w} height={4} rx={2} fill={c.shine} opacity={0.75} />
      ))}
      <g>
        <path d="M956 268 Q1090 290 1224 268 L1218 294 Q1090 310 962 294Z" fill={c.ink} />
        <path d="M970 293 Q1090 308 1210 293 L1207 309 Q1090 322 973 309Z" fill={RED} />
        <rect x={984} y={340} width={212} height={17} fill={RED} /><rect x={1081} y={310} width={18} height={32} fill={RED} />
        <path d="M1002 311 h22 l-4 156 h-26z M1156 311 h22 l8 156 h-26z" fill={RED} />
        <path d="M990 470 h34 v7 h-34z M1156 470 h34 v7 h-34z" fill={c.ink} opacity={0.5} />
        <path d="M996 484 h24 l-3 46 h-18z M1160 484 h24 l-3 46 h-18z" fill={RED} opacity={0.28} />
      </g>
      <g><path d="M560 470 h96 l-16 20 h-64z" fill={c.ink} /><path d="M604 398 v68 h-34z M610 408 l30 58 h-30z" fill="#fff" /></g>
      <path d="M0 560 V500 Q110 470 230 520 Q300 548 380 560Z M1440 560 V486 Q1350 476 1290 524 Q1262 546 1220 560Z" fill={c.hills[2]} />
      {(season === "spring" || season === "autumn" || season === "winter") && Array.from({ length: 34 }, (_, i) => {
        const x = (i * 263 + 90) % 1440, y = (i * 149 + 40) % 420;
        if (season === "winter") return <circle key={i} cx={x} cy={y} r={2 + (i % 3)} fill="#fff" />;
        return <ellipse key={i} cx={x} cy={y} rx={7} ry={4.4} transform={`rotate(${i * 47} ${x} ${y})`} fill={season === "spring" ? (i % 2 ? "#ea93a8" : "#fff") : i % 2 ? "#dd5128" : "#e9a03a"} />;
      })}
    </>
  );
  return (
    <div className="hero-art" style={{ background: c.sky[1] }}>
      <svg className="wide" viewBox="0 0 1440 560" preserveAspectRatio="xMidYMax slice" aria-hidden="true">{art}</svg>
      <svg className="tall" viewBox="870 170 440 390" preserveAspectRatio="xMidYMax slice" aria-hidden="true">{art}</svg>
    </div>
  );
}
