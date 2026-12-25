"""Pure rules for municipal event lists: dates, travel relevance, event type.

Municipal "events" mix festivals with health checks, subsidies and parenting
classes, so rows are filtered to what a traveller might go and see.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date

_ERAS = {"令和": 2018, "平成": 1988}
_DATE = re.compile(r"(?:(\d{4})|(令和|平成)\s*(\d{1,2}|元))\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})")


def clean(value: object) -> str:
    """NFKC (full-width digits, spaces) with whitespace collapsed."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", str(value or ""))).strip()


def parse_date(value: object) -> date | None:
    """2026-12-01, 2026/4/1 or 令和7年1月14日. Vague text (4月頃) gives None."""
    m = _DATE.match(clean(value))
    if not m:
        return None
    year, era, era_year, month, day = m.groups()
    y = int(year) if year else _ERAS[era] + (1 if era_year == "元" else int(era_year))
    if y >= 9999:  # used in the data for "no date"
        return None
    try:
        return date(y, int(month), int(day))
    except ValueError:
        return None


# First match decides the type. A match also marks the event as worth a visit even
# if its name contains a _NOT_TRAVEL word (子育て応援コンサート).
_KINDS: list[tuple[str, re.Pattern[str]]] = [
    ("illumination", re.compile(r"イルミネーション|ライトアップ|ルミナリエ|灯籠|灯ろう|キャンドル|花灯路")),
    ("exhibition", re.compile(r"(?:特別|企画|写真|美術|作品|絵画|書道|巡回|常設|回顧)展|展覧会|展示|博覧会|ギャラリー")),
    ("festival", re.compile(
        r"祭(?!日)|まつり|フェス|花火|だんじり|盆踊|パレード|カーニバル|クリスマス|正月|門松|節分|ひな|七夕|初詣")),
    ("market", re.compile(r"マルシェ|マーケット|朝市|蚤の市|手づくり市|手作り市|物産|フリマ|バザー|キッチンカー")),
    ("music", re.compile(r"コンサート|ライブ|ジャズ|演奏会|音楽会|寄席|落語|演劇|ダンス|パフォーマンス|シネマ|映画|上映")),
    ("nature", re.compile(r"観察会|花見|紅葉|桜|梅林|ホタル|星空|天体|ハイキング|自然|凧|森の|いちご狩|収穫体験")),
    ("sports", re.compile(r"マラソン|駅伝|ウォーク(?!.*講習)|サイクリング|観戦")),
]

# Classes and services, whatever they are about (ダンス教室, 自然講座).
_NEVER = re.compile(r"教室|講座|講習|セミナー|研修|相談|健診|検診|検査|接種")
_NOT_TRAVEL = re.compile(
    r"測定|感染症|アレルギー|離乳食|マタニティ|妊娠|乳幼児|赤ちゃん|育児|子育て|"
    r"おはなし|絵本|読み聞かせ|講演|説明会|勉強会|シンポジウム|"
    r"募集|申請|申込|補助|助成|支援|給付|お知らせ|求人|就職|採用|選挙|審議会|委員会|総会|議会|"
    r"ボランティア|献血|訓練|清掃|認知症|介護|ピンコロ"
)
_LONG_RUNNING_DAYS = 180


def event_kind(name: str) -> str | None:
    return next((kind for kind, pattern in _KINDS if pattern.search(name)), None)


def is_for_travellers(name: str, start: date, end: date) -> bool:
    if _NEVER.search(name):
        return False
    if event_kind(name):
        return True
    if _NOT_TRAVEL.search(name):
        return False
    # Without a sign of being a festival, show etc., a half-year "event" is a service.
    return (end - start).days < _LONG_RUNNING_DAYS
