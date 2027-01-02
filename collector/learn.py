"""What a place means in history, at school and in the world, and for whom it is worth a visit.

`sources/data/learn.json` was written from the pages each entry names, on the
day the file gives. `units` are parts of the national course of study (the
ministry of education's 学習指導要領), not of any one textbook. Only chosen
places have an entry; `name`, `lat` and `lng` find them among the spots as with
the guides.

    python learn.py > ../docs/LEARN.md    # the same as a table for people
"""

from __future__ import annotations

import json
import os

import guides

FILE = os.path.join(os.path.dirname(__file__), "sources", "data", "learn.json")


def read() -> dict:
    with open(FILE, encoding="utf-8") as fh:
        return json.load(fh)


def entry(data: dict, place: dict) -> dict:
    """A place with its units and readers written out, as the site shows it."""
    return {**{k: place.get(k) for k in ("meaning", "world", "heritage", "charm", "see", "sources")},
            "units": [{"id": u, **data["units"][u]} for u in place["units"]],
            "who": [{"id": w, "label": data["who"][w]} for w in place["who"]]}


def load(conn) -> int:
    """The table holds what the file says, nothing else."""
    data = read()
    with conn.cursor() as cur:
        cur.execute("SELECT id::text, name, ST_Y(location::geometry), ST_X(location::geometry) FROM spots "
                    "WHERE status = 'published' AND location IS NOT NULL")
        found = guides.match(data["places"], cur.fetchall())
        cur.execute("DELETE FROM lessons")
        cur.executemany("INSERT INTO lessons (spot_id, data, as_of) VALUES (%s, %s, %s)",
                        [(id_, json.dumps(entry(data, p), ensure_ascii=False), data["as_of"]) for id_, p in found.items()])
    conn.commit()
    return len(found)


def table(data: dict) -> str:
    cell = lambda s: str(s).replace("|", "／")  # noqa: E731
    out = ["# 場所の意味と、学校で習う内容とのつながり", "",
           f"{data['as_of']} に調べました。`collector/sources/data/learn.json` から作った表です（直すときは JSON を直し、`cd collector && python learn.py > ../docs/LEARN.md`）。", "",
           "「学校で習う内容」は、文部科学省の学習指導要領の項目です。特定の教科書の何ページ、という意味ではありません。", "",
           f"## 場所（{len(data['places'])}）", "", "| 場所 | 学校で習う内容 | 世界での位置づけ | もとにしたページ |", "|---|---|---|---|"]
    for p in data["places"]:
        pages = "<br>".join(f"[{cell(s['label'])}]({s['url']}){'' if s['opened'] else '（中身は未確認）'}" for s in p["sources"])
        out.append(f"| {cell(p['name'])} | {'、'.join(data['units'][u]['label'] for u in p['units'])} | {cell(p['world'] or '世界遺産ではない')} | {pages} |")
    out += ["", "## 学校で習う内容", "", "| 項目 | 学年と教科 | 内容 |", "|---|---|---|"]
    out += [f"| {u['label']} | [{u['grade']}]({u['url']}) | {cell(u['text'])} |" for u in data["units"].values()]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    print(table(read()), end="")
