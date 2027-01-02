"""Cycling routes: where to ride, what is on the way, and the views worth a ride.

`sources/data/rides.json` was written from the official pages each entry names,
on the day the file gives. Two routes carry the line the ministry of transport
publishes (simplified to within 8 m, as an encoded polyline); the others have
only their stops, in order, because no official line may be copied. A line is
never guessed.

    python rides.py > ../docs/CHECKED_RIDES.md    # the same as a table for people
"""

from __future__ import annotations

import json
import os

FILE = os.path.join(os.path.dirname(__file__), "sources", "data", "rides.json")
LEVELS = {1: "初級", 2: "中級", 3: "上級"}


def read() -> dict:
    with open(FILE, encoding="utf-8") as fh:
        return json.load(fh)


def pages() -> list[dict]:
    """What the weekly look at the official pages needs to know."""
    data = read()
    return [{"name": e["name"], "page": e["page"], "as_of": data["as_of"]} for e in data["rides"] + data["views"]]


def decode(line: str) -> list[tuple[float, float]]:
    """(lat, lng) pairs of an encoded polyline."""
    out, at, i = [], [0, 0], 0
    while i < len(line):
        for axis in (0, 1):
            value = shift = 0
            while True:
                bits = ord(line[i]) - 63
                i += 1
                value |= (bits & 31) << shift
                shift += 5
                if bits < 32:
                    break
            at[axis] += ~(value >> 1) if value & 1 else value >> 1
        out.append((at[0] / 1e5, at[1] / 1e5))
    return out


def wkt(entry: dict) -> str | None:
    if entry.get("line"):
        return f"LINESTRING({', '.join(f'{lng} {lat}' for lat, lng in decode(entry['line']))})"
    points = [p for p in entry.get("stops", [entry]) if "lat" in p]
    return f"MULTIPOINT({', '.join('({} {})'.format(p['lng'], p['lat']) for p in points)})" if points else None


def load(conn) -> int:
    """The table holds what the file says, nothing else."""
    data = read()
    rows = [("route", r["id"], r) for r in data["rides"]] + [("view", f"view-{i}", v) for i, v in enumerate(data["views"], 1)]
    with conn.cursor() as cur:
        cur.execute("DELETE FROM rides")
        cur.executemany(
            "INSERT INTO rides (id, kind, sort, data, path, as_of) VALUES (%s, %s, %s, %s, ST_GeogFromText(%s), %s)",
            [(id_, kind, i, json.dumps(entry, ensure_ascii=False), wkt(entry), data["as_of"]) for i, (kind, id_, entry) in enumerate(rows)])
    conn.commit()
    return len(rows)


def table(data: dict) -> str:
    cell = lambda s: str(s).replace("|", "／")  # noqa: E731
    out = ["# 調べた自転車のコースと景色", "", f"{data['as_of']} に公式のページで確かめました。`collector/sources/data/rides.json` から作った表です（直すときは JSON を直し、`cd collector && python rides.py > ../docs/CHECKED_RIDES.md`）。", "",
           f"## コース（{len(data['rides'])}）", "", "| コース | 距離 | 登り | むずかしさ | 道の線 | 立ち寄る所（位置が分かる数） | 確かめたページ |", "|---|---|---|---|---|---|---|"]
    for r in data["rides"]:
        known = sum("lat" in s for s in r["stops"])
        out.append("| " + " | ".join(map(cell, (r["name"], f"{r['km']}km", f"{r['climb_m']:,}m" if "climb_m" in r else "不明", LEVELS[r["level"]],
                                                "公式の線" if r.get("line") else "なし（公式の地図へリンク）", f"{len(r['stops'])}（{known}）", f"[{r['credit']}]({r['page']})"))) + " |")
    out += ["", f"## 自転車でこそ行きたい景色（{len(data['views'])}）", "", "| 場所 | 自転車がよい理由 | いちばん近い駅 | 確かめたページ |", "|---|---|---|---|"]
    for v in data["views"]:
        seen = "" if v.get("opened", True) else "（検索の結果で確認。ページは開いていない）"
        out.append("| " + " | ".join(map(cell, (v["name"], v["why"], f"{v['station']}駅から直線{v['station_km']}km" if "station" in v else "島に駅がない", f"[{v['label']}]({v['page']}){seen}"))) + " |")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    print(table(read()), end="")
