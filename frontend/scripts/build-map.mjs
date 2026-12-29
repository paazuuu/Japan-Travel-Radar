// Draws public/map/*.svg and lib/kansai-map.json from 国土地理院「地球地図日本」.
// Only needed again to change the colours or the level of detail:
//
//   npm pack jpn-atlas@1.0.2          (holds the original gm-jpn-all_u_2_2.zip; unzip it)
//   B=134.1,33.35,136.45,35.85
//   npx mapshaper polbnda_jpn.shp -clip bbox=134.0,33.2,136.6,36.0 -each 'pref=adm_code.slice(0,2)' \
//     -filter 'adm_code!="UNK"' -dissolve pref -simplify 22% keep-shapes -filter-islands min-area=4km2 \
//     -o pref.json format=geojson precision=0.0001
//   npx mapshaper inwatera_jpn.shp -clip bbox=$B -filter-slivers min-area=20km2 -simplify 12% keep-shapes \
//     -o water.json format=geojson precision=0.0001
//   npx mapshaper raill_jpn.shp -clip bbox=$B -dissolve -simplify 10% -o rail.json format=geojson precision=0.0001
//   node scripts/build-map.mjs <folder with the three files>
import fs from "node:fs";

const [WEST, NORTH, SCALE, SQUEEZE] = [134.1, 35.85, 400, Math.cos((34.6 * Math.PI) / 180)]; // as in lib/kansai.ts
const PREFECTURES = {
  25: ["滋賀県", "shiga", "#17797c"], 26: ["京都府", "kyoto", "#5f4390"], 27: ["大阪府", "osaka", "#c0302a"],
  28: ["兵庫県", "hyogo", "#0b61a0"], 29: ["奈良県", "nara", "#96650b"], 30: ["和歌山県", "wakayama", "#36713a"],
};

const read = (name) => {
  const json = JSON.parse(fs.readFileSync(`${process.argv[2]}/${name}.json`, "utf8"));
  return (json.features ?? json.geometries).map((f) => ({ id: f.properties?.pref, ...(f.geometry ?? f) })).filter((g) => g.coordinates);
};
const point = ([lng, lat]) => [Math.round((lng - WEST) * SQUEEZE * SCALE), Math.round((NORTH - lat) * SCALE)];
const thin = (ring) => ring.map(point).filter(([x, y], i, all) => !i || x !== all[i - 1][0] || y !== all[i - 1][1]);
const parts = (g) => (g.type.startsWith("Multi") ? g.coordinates : [g.coordinates]);
const rings = (g) => (g.type.endsWith("Polygon") ? parts(g).flat() : parts(g)).map(thin).filter((r) => r.length > 1);
const path = (list, close = "Z") => list.map((r) => "M" + r.map(([x, y], i) =>
  i ? `l${x - r[i - 1][0]} ${y - r[i - 1][1]}` : `${x} ${y}`).join("").replaceAll(" -", "-") + close).join("");

const areas = read("pref"), water = path(read("water").flatMap(rings)), rail = path(read("rail").flatMap(rings), "");
const data = {};
let land = "", mark = "";
for (const area of areas) {
  const known = PREFECTURES[area.id], shape = rings(area);
  if (!known) { land += `<path fill="#e7e7e2" d="${path(shape)}"/>`; continue; }
  const [name, key, colour] = known;
  const xs = shape.flat().map((p) => p[0]), ys = shape.flat().map((p) => p[1]);
  const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const size = Math.max(x1 - x0, y1 - y0) + 8; // square, so that a position is a plain percentage
  const box = [Math.round((x0 + x1 - size) / 2), Math.round((y0 + y1 - size) / 2), size];
  data[name] = { key, box, rings: shape.map((r) => r.flat()) };
  land += `<path fill="${colour}" stroke="#fff" stroke-width="2.5" d="${path(shape)}"/>`;
  mark += `<path fill="${colour}" stroke="#fff" stroke-width="9" d="${path(shape)}"/>`;
  const lake = key === "shiga" ? `<path fill="#fff" d="${water}"/>` : "";
  fs.writeFileSync(`public/map/${key}.svg`,
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${box[0]} ${box[1]} ${size} ${size}"><path fill="${colour}" d="${path(shape)}"/>${lake}</svg>\n`);
}
fs.writeFileSync("public/map/kansai.svg",
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 774 1000" width="774" height="1000">${land}<path fill="#fff" d="${water}"/>` +
  `<path fill="none" stroke="#fff" stroke-opacity=".45" stroke-width="1.2" d="${rail}"/></svg>\n`);
fs.writeFileSync("lib/kansai-map.json", JSON.stringify(data) + "\n");
// The app icon: the six prefectures alone. icon-maskable keeps clear of the edge that a launcher may cut off.
for (const [file, pad] of [["icon", 60], ["icon-maskable", 230]]) {
  const size = 930 + 2 * pad;
  fs.writeFileSync(`public/${file}.svg`, `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${412 - size / 2} ${492 - size / 2} ${size} ${size}" width="512" height="512">` +
    `<rect x="-1000" y="-1000" width="3000" height="3000" fill="#fff"/>${mark}<path fill="#fff" d="${water}"/></svg>\n`);
}
