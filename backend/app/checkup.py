"""Is this site able to do what it is for (00_README.md), and if not, what to do?

Starts from how it would fail: nothing collected, collection stopped, nothing
analysed, no backup, no plan for the trip the project was made for. Shown on
/admin, and as text by `python -m app.checkup` (scripts/check.sh).

The text is meant to be pasted to someone who helps, so it holds no keys and no
personal data.
"""

from __future__ import annotations

import re
import sys
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import hours
from app.schemas import PlanRequest

OK, WAIT, FIX = "ok", "wait", "fix"
WORDS = {OK: "正常", WAIT: "確認", FIX: "要対応"}

# "最初の実用MVP" in 14_DEVELOPMENT_PLAN.md
SPOTS, RESTAURANTS = 100, 50
KANSAI = ("25", "26", "27", "28", "29", "30")
COLLECT = "./scripts/collect.sh を実行してください"
# 00_README.md: 「大阪から日帰り、予算5,000円、景色重視、魚料理、車なし」
GOAL = {"origin": "大阪", "days": 1, "budget": 5000, "purpose": "絶景", "food": "魚", "transport": "train"}
REASONS = {"timeout": "時間内に返事がありませんでした", "http": "相手のサーバーから受け取れませんでした",
           "parse": "届いたデータを読めませんでした", "db": "データベースに保存できませんでした"}


def _check(name: str, state: str, detail: str, action: str | None = None) -> dict:
    return {"name": name, "state": state, "detail": detail, "action": action}


def _ago(when: datetime) -> str:
    return when.astimezone(hours.JST).strftime("%-m月%-d日 %H:%M")


def _old(when: datetime | None, days: float = 2) -> bool:
    return when is None or datetime.now(timezone.utc) - when > timedelta(days=days)


def _spots(db: Session) -> dict:
    regions = db.execute(text("SELECT count(*) FROM prefectures WHERE code = ANY(:codes)"), {"codes": list(KANSAI)}).scalar_one()
    if regions < len(KANSAI):  # everything collected would lack its prefecture
        return _check("最初のデータ", FIX, "府県の一覧が入っていません", f"./scripts/seed.sh を実行し、そのあと {COLLECT}")
    n = db.execute(text("SELECT count(*) FROM spots WHERE status = 'published'")).scalar_one()
    enough = n >= SPOTS
    return _check("観光地", OK if enough else WAIT, f"{n:,}か所" + ("" if enough else f"（目標 {SPOTS}か所）"),
                  None if enough else COLLECT)


def _restaurants(db: Session) -> dict:
    n = db.execute(text("SELECT count(*) FROM restaurants")).scalar_one()
    none = db.execute(text("""
        SELECT p.name FROM prefectures p WHERE p.code = ANY(:codes)
          AND NOT EXISTS (SELECT FROM restaurants r WHERE r.prefecture_id = p.id) ORDER BY p.code
    """), {"codes": list(KANSAI)}).scalars().all()
    detail = f"{n:,}店" + (f"。{'・'.join(none)}はまだありません" if none else "")
    good = n >= RESTAURANTS and not none
    return _check("飲食店", OK if good else WAIT, detail, None if good else COLLECT)


def _facts(db: Session) -> dict:
    row = db.execute(text("""
        SELECT count(*) AS n, count(opening_hours) AS hours,
               count(COALESCE(estimated_budget_min, estimated_budget_max)) AS price, count(image_url) AS photo
        FROM spots WHERE status = 'published'
    """)).mappings().one()
    detail = f"営業時間 {row['hours']:,}件、料金 {row['price']:,}件、写真 {row['photo']:,}件"
    missing = [word for word, key in (("営業時間", "hours"), ("料金", "price"), ("写真", "photo")) if not row[key]]
    return _check("観光地の詳しい情報", WAIT if missing else OK, detail + (f"。{'・'.join(missing)}がまだありません" if missing else ""),
                  f"「情報源」に要対応がなければ、{COLLECT}" if missing else None)


def _last_collection(db: Session) -> dict:
    last = db.execute(text("SELECT max(started_at) FROM collector_runs")).scalar()
    if last is None:
        return _check("毎日の収集", FIX, "まだ一度も動いていません", COLLECT)
    late = _old(last)
    return _check("毎日の収集", FIX if late else OK, f"最後は {_ago(last)}" + ("。2日以上動いていません" if late else ""),
                  "docker compose up -d collector を実行してください" if late else None)


def _advice(source_key: str, message: str) -> str | None:
    if re.search(r"\b403\b", message) and source_key in ("wikidata", "place_facts"):
        return ".env の COLLECTOR_USER_AGENT に、連絡先の入った名前を設定してください（例: MyTravelSite/1.0 (連絡先のURL)）"
    if source_key.startswith("youtube"):
        return ".env の YOUTUBE_API_KEY を確認してください"
    return "次の収集でもう一度試します。何日も続くときは、この内容を開発者に伝えてください"


def _sources(db: Session) -> list[dict]:
    """The latest run of each source; one that is fine only counts towards the total."""
    runs = db.execute(text("""
        SELECT DISTINCT ON (r.source_key) r.id, r.source_key, COALESCE(s.source_name, r.source_key) AS name,
               r.status, r.fetched, r.error_count, r.started_at
        FROM collector_runs r LEFT JOIN sources s ON s.id = r.source_id
        WHERE r.started_at > now() - interval '7 days' AND r.status <> 'running'
        ORDER BY r.source_key, r.started_at DESC
    """)).mappings().all()
    out, fine = [], 0
    for r in runs:
        if r["status"] == "success" and not r["error_count"]:
            fine += 1
            continue
        kind, message = db.execute(text("""
            SELECT error_type, message FROM collection_errors WHERE run_id = :id ORDER BY created_at LIMIT 1
        """), {"id": r["id"]}).first() or ("", "")
        message = re.sub(r"\?\S*", "", message or "").strip()[:140]     # an address can carry a key after the "?"
        name = {"place_facts": "営業時間・料金・写真のまとめ", "bundled_facts": "同梱の営業時間・料金"}.get(r["source_key"], r["name"])
        partly = r["status"] == "success" and r["fetched"] > 0
        out.append(_check(f"情報源: {name}", WAIT if partly else FIX,
                          f"{_ago(r['started_at'])}。{r['fetched']:,}件を取得、失敗 {r['error_count']}件。"
                          f"{REASONS.get(kind, '取得できませんでした')}（{message}）",
                          _advice(r["source_key"], message)))
    if fine:
        out.insert(0, _check("情報源", OK, f"{fine}個は最後の収集に失敗がありません"))
    return out


def _pages(db: Session) -> dict | list:
    """Official pages that say something else than when their prices and hours were taken."""
    total, changed, names = db.execute(text("""
        SELECT count(*), count(*) FILTER (WHERE now_lines IS NOT NULL),
               array_agg(names[1] ORDER BY changed_at DESC) FILTER (WHERE now_lines IS NOT NULL) FROM watched_pages
    """)).one()
    if not total:
        return []
    if not changed:
        return _check("公式ページの変化", OK, f"{total:,}ページに、まだ見ていない変化はありません")
    more = f"など{changed:,}ページ" if changed > 5 else ""
    return _check("公式ページの変化", WAIT, f"料金・時間・休みの記述が変わりました: {'、'.join(names[:5])}{more}",
                  "管理画面の「公式ページ」で、変わったところを見てください（/admin/pages）")


def _analysis(db: Session) -> dict:
    waiting = db.execute(text("""
        SELECT count(*) FROM spots s WHERE s.status = 'published'
          AND NOT EXISTS (SELECT FROM spot_analyses a WHERE a.spot_id = s.id)
    """)).scalar_one()
    last = db.execute(text("SELECT max(score_date) FROM trend_scores")).scalar()
    start = "docker compose up -d worker を実行し、数分待ってください"
    if last is None:
        return _check("分類と順位", FIX, "順位がまだ計算されていません", start)
    late = (datetime.now(timezone.utc).date() - last).days > 1
    detail = f"順位は {last.month}月{last.day}日の計算" + (f"。分類待ちが {waiting:,}か所" if waiting else "")
    return _check("分類と順位", FIX if late else WAIT if waiting else OK, detail, start if late or waiting else None)


def _backup(db: Session) -> dict:
    last = db.execute(text("SELECT max(finished_at) FROM backup_runs WHERE status = 'ok'")).scalar()
    if _old(last):
        return _check("バックアップ", FIX, f"最後の成功は {_ago(last)}" if last else "成功したものがまだありません",
                      "./scripts/backup.sh を実行してください")
    return _check("バックアップ", OK, f"最後の成功は {_ago(last)}（復元も確認済み）")


def _goal(db: Session) -> dict:
    from app.routers.planner import make_plan

    name = "旅行プラン（大阪から日帰り、5,000円、絶景、魚料理、電車）"
    try:
        _, plan, _ = make_plan(db, PlanRequest(**GOAL))
    except HTTPException as exc:
        return _check(name, FIX, str(exc.detail), COLLECT)
    lunch = next((i for i in plan.items if i.kind == "meal"), None)
    stops = "、".join(i.label for i in plan.items if i.kind in ("spot", "meal"))
    short = [what for what, there in (
        ("予算に収まるか分かりません" if plan.within_budget is None else "予算を超えています", plan.within_budget),
        ("絶景の場所がありません", any(s.match for s in plan.spots)),
        ("登録されたお店の昼食がありません", lunch and lunch.ref_id)) if not there]
    return _check(name, WAIT if short else OK, f"{stops}。合計 約{plan.total_cost:,}円" + "".join(f"。{s}" for s in short),
                  f"観光地と飲食店が増えると良くなります。{COLLECT}" if short else None)


def run(db: Session) -> list[dict]:
    out: list[dict] = []
    for check in (_goal, _spots, _restaurants, _facts, _last_collection, _sources, _pages, _analysis, _backup):
        try:
            found = check(db)
        except Exception as exc:  # noqa: BLE001 - one broken check must not hide the others
            db.rollback()
            found = _check(check.__name__.strip("_"), FIX, f"確認できませんでした（{type(exc).__name__}）",
                           "./scripts/migrate.sh を実行してから、もう一度確認してください")
        out += found if isinstance(found, list) else [found]
    return out


def report(checks: list[dict]) -> str:
    lines = [f"Travel Radar の点検結果 {_ago(datetime.now(timezone.utc))}"]
    for c in checks:
        lines.append(f"[{WORDS[c['state']]}] {c['name']}: {c['detail']}")
        if c["action"]:
            lines.append(f"    → {c['action']}")
    return "\n".join(lines)


def main() -> int:
    from app.db import SessionLocal

    with SessionLocal() as db:
        checks = run(db)
    print(report(checks))
    return 1 if any(c["state"] == FIX for c in checks) else 0


if __name__ == "__main__":
    sys.exit(main())
