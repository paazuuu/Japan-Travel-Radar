"""AI travel planner (08). Uses only DB data; every candidate carries a source.

Pipeline: constraint parse -> geospatial search -> candidate ranking ->
food search -> route -> budget -> itinerary -> validation -> persist.
The itinerary math lives in app.planner.engine (pure, tested); this module does
the DB queries and saves the reproducible plan.
"""

from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import hours, llm
from app.db import get_db
from app.planner import engine
from app.routers.auth import optional_user
from app.schemas import PlanOut, PlanRequest

router = APIRouter(prefix="/planner", tags=["planner"])

# Places a trip can start from when no coordinates are given.
ORIGINS = {
    "大阪": (34.7025, 135.4959), "梅田": (34.7025, 135.4959), "新大阪": (34.7335, 135.5002),
    "難波": (34.6627, 135.5010), "なんば": (34.6627, 135.5010), "天王寺": (34.6466, 135.5136),
    "関西空港": (34.4320, 135.2304), "京都": (34.9858, 135.7588),
    "神戸": (34.6790, 135.1780), "三宮": (34.6946, 135.1980), "姫路": (34.8277, 134.6904),
    "奈良": (34.6798, 135.8290), "和歌山": (34.2306, 135.1675), "大津": (35.0031, 135.8646),
    "近江八幡": (35.1224, 136.1026), "彦根": (35.2745, 136.2637), "白浜": (33.6815, 135.3868), "紀伊勝浦": (33.6286, 135.9421),
}
TRANSPORT_JA = {"train": "電車", "car": "車", "walk": "徒歩"}

# transport -> search radius (meters) for a day trip, and with a night away
RADIUS = {"train": (60000, 120000), "car": (90000, 150000), "walk": (6000, 6000)}
# Restaurants have these flags; other words are looked for in their descriptions.
FOOD_FLAGS = {
    "fish": ("魚", "海鮮", "刺身", "寿司", "fish", "seafood"),
    "meat": ("肉", "牛", "ステーキ", "meat"),
    "vegan": ("ヴィーガン", "ビーガン", "vegan"),
    "vegetarian": ("ベジタリアン", "vegetarian"),
}
# Kinds of restaurant by the words people type; OpenStreetMap only gives the kind.
FOOD_KINDS = {
    "ramen": ("ラーメン",), "udon": ("うどん",), "soba": ("そば", "蕎麦"), "sushi": ("寿司", "鮨", "すし"), "unagi": ("うなぎ", "鰻"),
    "tofu": ("豆腐", "ゆば", "湯葉"), "kyoto-cuisine": ("京料理", "懐石", "会席"), "shojin": ("精進",), "okonomiyaki": ("お好み焼",),
    "takoyaki": ("たこ焼",), "kushikatsu": ("串カツ", "串かつ"), "tonkatsu": ("とんかつ",), "tempura": ("天ぷら", "天麩羅"),
    "sukiyaki": ("すき焼", "しゃぶ"), "yakiniku": ("焼肉",), "steak": ("ステーキ",), "chicken": ("鳥料理", "鶏", "焼き鳥", "水炊き"),
    "curry": ("カレー",), "burger": ("バーガー",), "western": ("洋食", "フレンチ", "イタリア"), "chinese": ("中華", "中国料理"),
    "asian": ("韓国", "タイ料理", "インド"), "japanese": ("和食",), "izakaya": ("居酒屋",),
    "cafe": ("カフェ", "喫茶", "cafe"), "sweets": ("甘味", "スイーツ", "和菓子", "ぜんざい"),
}
NOT_A_MEAL = ("cafe", "sweets")
MEALS_PER_SPOT = 8
MEAL_RADIUS = {"train": 3000, "car": 6000, "walk": 1500}   # meters from the spot


def _resolve_origin(req: PlanRequest) -> tuple[float, float]:
    if req.origin_lat is not None and req.origin_lng is not None:
        return req.origin_lat, req.origin_lng
    name = req.origin.strip()
    # The whole name must match: "東京都" contains "京都".
    for candidate in (name, name.removesuffix("駅"), name[:-1] if name[-1:] in "市府県" else name):
        if candidate in ORIGINS:
            return ORIGINS[candidate]
    raise HTTPException(status_code=422, detail=f"出発地「{name}」は使えません。次から選んでください: {'、'.join(ORIGINS)}")


def _trip_hours(text_: str | None, start: date | None, days: int):
    """Opening times for each day of the trip; without a date, those of a usual day."""
    if not text_:
        return None
    if start is None:
        return [hours.usual(text_, datetime.now(hours.JST).date())] * days
    return [hours.on(text_, start + timedelta(days=i)) for i in range(days)]


def _candidate_spots(db: Session, req: PlanRequest, origin: tuple[float, float], radius: int) -> list[engine.Candidate]:
    """Spots in reach, most suitable first: those that fit the purpose, by popularity and distance.

    A purpose is a theme (絶景), a kind of place (お寺), or else a word to look for.

    How many of the tags a place has says little: a history museum is both 歴史 and
    文化, Kiyomizu-dera only 歴史. So one is enough, and the first, which is what was
    asked for by name, counts for a little more than the related ones.

    Popularity is the trend score plus, for places we have no reactions to, how
    many languages Wikipedia covers them in.
    """
    tags, kind = engine.purpose_to_tags(req.purpose), engine.purpose_to_kind(req.purpose)
    word = "" if tags or kind else (req.purpose or "").strip()
    rows = db.execute(text("""
        WITH latest AS (SELECT max(score_date) d FROM trend_scores),
             near AS (
                SELECT s.id, s.name, s.location, s.opening_hours,
                       COALESCE(s.recommended_stay_minutes, 90) AS stay,
                       COALESCE(s.estimated_budget_min, s.estimated_budget_max) AS price,
                       -- Looked up per spot: joins here get a disastrous plan once there are
                       -- many spots, because the number within a radius is underestimated.
                       COALESCE((SELECT t.trend_score FROM trend_scores t
                                 WHERE t.spot_id = s.id AND t.score_date = (SELECT d FROM latest)), 0)
                           + LEAST(COALESCE(s.fame, 0), 60) AS trend,
                       (SELECT count(*) FROM spot_analyses a, jsonb_array_elements_text(a.tags) tag
                        WHERE a.spot_id = s.id AND tag = ANY(CAST(:tags AS text[])))
                           + (:kind <> '' AND s.name ~ :kind)::int
                           + (:word <> '' AND position(:word IN concat_ws(' ', s.name, s.description)) > 0)::int AS match,
                       (EXISTS (SELECT FROM spot_analyses a WHERE a.spot_id = s.id AND a.tags ? :main)
                           OR (:kind <> '' AND s.name ~ :kind)) AS named,
                       COALESCE(s.official_url, s.source_url) AS source_url,
                       ST_Distance(s.location, ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography) AS dist
                FROM spots s
                WHERE s.status = 'published' AND s.location IS NOT NULL
                  AND s.subcategory IS DISTINCT FROM 'inn'     -- a place to sleep is not a stop
                  AND ST_DWithin(s.location, ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography, :radius)
             ),
             ranked AS (
                SELECT *, row_number() OVER (ORDER BY match = 0, trend + 10 * named::int - dist / 2000 DESC, id) AS suits,
                       -- what is cheap and close, for when the budget is tight
                       row_number() OVER (ORDER BY price IS NULL, price + dist / 20, dist, id) AS cheap,
                       -- well known without being far: what fills up a day
                       row_number() OVER (ORDER BY match = 0, trend - dist / 1000 DESC, id) AS handy
                FROM near
             )
        SELECT id, name, stay, price, trend, match, source_url, opening_hours,
               ST_Y(location::geometry) AS lat, ST_X(location::geometry) AS lng
        FROM ranked WHERE suits <= 30 OR cheap <= 20 OR handy <= 30
        ORDER BY suits
    """), {"lat": origin[0], "lng": origin[1], "radius": radius, "tags": tags,
          "main": tags[0] if tags else "", "kind": kind or "", "word": word}).mappings().all()
    return [
        engine.Candidate(id=str(r["id"]), name=r["name"], lat=r["lat"], lng=r["lng"], stay_min=r["stay"],
                         entrance=r["price"], match=r["match"], trend_score=float(r["trend"]),
                         source_url=r["source_url"],
                         hours=_trip_hours(r["opening_hours"], req.start_date, req.days))
        for r in rows
    ]


def _meals(db: Session, req: PlanRequest, spots: list[engine.Candidate], origin: tuple[float, float], radius: int,
           food: str | None) -> dict[str, list[engine.Candidate]]:
    """The nearest restaurants to each spot that suit the lunch budget, of the kind asked for.

    A restaurant without a known price is planned with the lunch budget. So is lunch
    near a spot where we know none: people eat there too, just not where we can say.
    """
    word = (food or "").strip().lower()
    here = "ST_SetSRID(ST_MakePoint(p.lng, p.lat), 4326)::geography"
    if not word:
        # Any restaurant will do: the location index finds the nearest directly.
        kind, source, nearest = "SELECT 1", "restaurants", f"r.location <-> {here}"
        suits = "AND COALESCE(r.category, '') <> ALL(CAST(:light AS text[]))"
    else:
        # The index would have to pass by everything of another kind, so pick those out first.
        flags = [flag for flag, words in FOOD_FLAGS.items() if any(w in word for w in words)]
        matches = " AND ".join(flags) or (
            "(category = ANY(CAST(:kinds AS text[])) OR position(:word IN lower(concat_ws(' ', name, subcategory, description))) > 0)")
        kind = f"""
            SELECT *, ST_Y(location::geometry) AS y, ST_X(location::geometry) AS x FROM restaurants
            WHERE ST_DWithin(location, ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography, :radius) AND {matches}"""
        source, suits, nearest = "kind", "", "(r.y - p.lat) ^ 2 + ((r.x - p.lng) * cosd(p.lat)) ^ 2"
    params = {"ids": [s.id for s in spots], "lats": [s.lat for s in spots], "lngs": [s.lng for s in spots],
              "lat": origin[0], "lng": origin[1], "radius": radius, "n": MEALS_PER_SPOT, "word": word, "budget": req.meal_budget,
              "near": MEAL_RADIUS[req.transport], "light": list(NOT_A_MEAL),
              "kinds": [k for k, words in FOOD_KINDS.items() if any(w in word for w in words)]}
    query = f"""
        WITH kind AS MATERIALIZED ({kind})
        SELECT p.spot_id, r.id, r.name, r.price, r.source_url, r.lat, r.lng, r.opening_hours
        FROM unnest(CAST(:ids AS uuid[]), CAST(:lats AS float8[]), CAST(:lngs AS float8[])) AS p(spot_id, lat, lng)
        CROSS JOIN LATERAL (
            SELECT r.id, r.name, r.opening_hours, COALESCE(r.price_min, r.price_max) AS price,
                   COALESCE(r.source_url, r.official_url) AS source_url,
                   ST_Y(r.location::geometry) AS lat, ST_X(r.location::geometry) AS lng
            FROM {source} r
            WHERE ST_DWithin(r.location, {here}, :near)
              AND COALESCE(r.price_min, r.price_max, 0) <= :budget {suits}
            ORDER BY {nearest}
            LIMIT :n
        ) r
    """
    rows = db.execute(text(query), {k: v for k, v in params.items() if f":{k}" in query}).mappings().all()
    places: dict[str, engine.Candidate] = {}
    meals: dict[str, list[engine.Candidate]] = {}
    for r in rows:
        place = places.get(str(r["id"])) or places.setdefault(str(r["id"]), engine.Candidate(
            id=str(r["id"]), name=r["name"], lat=r["lat"], lng=r["lng"],
            entrance=req.meal_budget if r["price"] is None else r["price"], assumed=r["price"] is None,
            source_url=r["source_url"], hours=_trip_hours(r["opening_hours"], req.start_date, req.days)))
        meals.setdefault(str(r["spot_id"]), []).append(place)
    if meals or not word:
        for s in spots:
            meals.setdefault(s.id, []).append(engine.Candidate(
                id=f"near {s.id}", name=f"{s.name}の近くで", lat=s.lat, lng=s.lng, entrance=req.meal_budget,
                assumed=True, anywhere=True))
    return meals


def _length(days: int) -> str:
    return "日帰り" if days == 1 else f"{days - 1}泊{days}日"


def _summary(req: PlanRequest, plan: engine.PlanResult, notes: list[str]) -> str:
    text_ = (f"{req.origin}発 {_length(req.days)}・{TRANSPORT_JA[req.transport]}・{req.purpose or '観光'}。"
             f"{len(plan.spots)}スポット、合計 約¥{plan.total_cost:,}")
    if plan.unknown_costs:
        text_ += f"＋料金不明{plan.unknown_costs}件"
    if req.budget is not None:
        verdict = {True: "予算内", False: "予算超過", None: "料金不明の分があるため、予算内か判断できません"}
        text_ += f"（予算¥{req.budget:,}: {verdict[plan.within_budget]}）"
    return "。".join([text_, *notes]) + "。"


def make_plan(db: Session, req: PlanRequest) -> tuple[tuple[float, float], engine.PlanResult, list[str]]:
    """Where the trip starts, the plan, and what the traveller should know about it. Saves nothing."""
    origin = _resolve_origin(req)
    radius = RADIUS[req.transport][req.days > 1]
    spots = _candidate_spots(db, req, origin, radius)
    if not spots:
        raise HTTPException(status_code=404, detail="出発地の近くにスポットが見つかりませんでした")

    notes: list[str] = []
    food = (req.food or "").strip() or None
    trip = engine.Trip(origin=origin, origin_name=req.origin, transport=req.transport, party_size=req.party_size,
                       budget=req.budget, days=req.days, spots_per_day=req.max_spots,
                       meals=_meals(db, req, spots, origin, radius, food))
    if food and not trip.meals:
        notes.append(f"「{food}」のお店が1人{req.meal_budget:,}円までで見つからなかったため、ほかのお店にしました")
        food, trip.meals = None, _meals(db, req, spots, origin, radius, None)

    def fits(c: engine.Choice | None) -> bool:
        return c is not None and (req.budget is None or c.plan.planning_cost <= req.budget)

    choice = engine.choose(trip, spots)
    if food and not fits(choice):
        trip.meals = _meals(db, req, spots, origin, radius, None)
        other = engine.choose(trip, spots)
        if fits(other):
            choice = other
            notes.append(f"「{food}」のお店では予算に収まらなかったため、ほかのお店にしました")
    if choice is None:
        raise HTTPException(status_code=422, detail=f"この条件で{_length(req.days)}のプランは作れませんでした。"
                                                    "日数を減らすか、移動手段や出発地を変えてください")
    plan = choice.plan
    if choice.adjusted:
        notes.append("予算に合わせて場所を選び直しました" if fits(choice) else
                     "予算に収まる組み合わせが見つからなかったため、費用をおさえたプランです")
    if req.purpose and not any(s.match for s in plan.spots):
        notes.append(f"「{req.purpose}」に合う場所は入っていません")
    if len(plan.spots) < req.days * req.max_spots and (fits(choice) or req.budget is None):
        notes.append(f"{'予算や時間' if choice.adjusted else '時間'}の都合で、希望より少ないスポット数です")

    lunches = [i for i in plan.items if i.kind == "meal"]
    if any(i.cost_assumed and i.ref_id for i in lunches):
        notes.append(f"料金が分からないお店は、昼食の予算（1人{req.meal_budget:,}円）で計算しています")
    if any(not i.ref_id for i in lunches):
        notes.append("登録されたお店が近くにないか、開いていない所では、昼食の時間と予算だけを取っています")
    hours_of = {s.id: s.hours for s in plan.spots}
    visits = [(hours_of[i.ref_id], i.day) for i in plan.items if i.kind == "spot"]
    if unsure := sum(not times or times[day - 1] is None for times, day in visits):
        notes.append(f"営業時間が分からない場所が{unsure}件あります。行く前に確認してください")
    if req.start_date is None and unsure < len(plan.spots):
        notes.append("定休日は、出発日を入れると確認します")
    return origin, plan, notes


@router.post("/generate", response_model=PlanOut)
def generate(req: PlanRequest, db: Session = Depends(get_db),
             user: dict | None = Depends(optional_user)) -> PlanOut:
    origin, plan, notes = make_plan(db, req)
    summary = _summary(req, plan, notes)
    # Optional LLM narrative from the structured plan (facts only; no invention).
    if llm.available():
        nicer = llm.plan_summary({
            "origin": req.origin, "days": req.days, "transport": req.transport, "budget": req.budget,
            "purpose": req.purpose, "food": req.food,
            "spots": [c.name for c in plan.spots],
            "total_cost": plan.total_cost, "total_excludes": "宿泊費・夕食",
            "stops_with_unknown_price": plan.unknown_costs,
            "within_budget": plan.within_budget, "notes": notes,
        })
        if nicer:
            summary = nicer

    plan_id = _persist(db, req, origin, plan, summary, user_id=user["id"] if user else None)
    return _to_out(db, plan_id)


def _persist(db: Session, req: PlanRequest, origin, result: engine.PlanResult, summary: str,
             user_id: str | None = None) -> str:
    prefs = {"purpose": req.purpose, "food": req.food, "travel_type": req.travel_type, "meal_budget": req.meal_budget}
    pid = db.execute(text("""
        INSERT INTO travel_plans (origin, origin_lat, origin_lng, start_date, days, budget,
                                  party_size, transport, preferences, summary, total_cost,
                                  within_budget, user_id)
        VALUES (:origin, :lat, :lng, :start_date, :days, :budget, :party, :transport,
                CAST(:prefs AS JSONB), :summary, :total, :within, :user_id)
        RETURNING id
    """), {
        "origin": req.origin, "lat": origin[0], "lng": origin[1], "start_date": req.start_date,
        "days": req.days, "budget": req.budget, "party": req.party_size, "transport": req.transport,
        "prefs": json.dumps(prefs, ensure_ascii=False), "summary": summary,
        "total": result.total_cost, "within": result.within_budget, "user_id": user_id,
    }).scalar_one()

    if user_id:
        db.execute(text("INSERT INTO user_saved_plans (user_id, plan_id) VALUES (:u, :p)"),
                   {"u": user_id, "p": pid})

    for it in result.items:
        db.execute(text("""
            INSERT INTO travel_plan_items (plan_id, sequence, day, kind, spot_id, restaurant_id,
                                           label, start_time, end_time, estimated_cost, cost_assumed,
                                           travel_time, source_url)
            VALUES (:plan, :seq, :day, :kind, :spot, :rest, :label, :st, :et, :cost, :assumed, :tt, :src)
        """), {
            "plan": pid, "seq": it.sequence, "day": it.day, "kind": it.kind,
            "spot": it.ref_id if it.kind in ("spot",) else None,
            "rest": it.ref_id if it.kind in ("meal", "cafe") else None,
            "label": it.label, "st": it.start_time, "et": it.end_time,
            "cost": it.estimated_cost, "assumed": it.cost_assumed, "tt": it.travel_time, "src": it.source_url,
        })
    db.commit()
    return str(pid)


def _to_out(db: Session, plan_id: str) -> PlanOut:
    plan = db.execute(text("SELECT * FROM travel_plans WHERE id = :id"), {"id": plan_id}).mappings().first()
    if plan is None:
        raise HTTPException(status_code=404, detail="plan not found")
    items = db.execute(text("""
        SELECT i.sequence, i.day, i.kind, i.label, i.start_time, i.end_time, i.estimated_cost, i.cost_assumed, i.travel_time,
               i.spot_id, i.restaurant_id, i.source_url,
               ST_Y(COALESCE(s.location, r.location)::geometry) AS lat,
               ST_X(COALESCE(s.location, r.location)::geometry) AS lng
        FROM travel_plan_items i
        LEFT JOIN spots s ON s.id = i.spot_id
        LEFT JOIN restaurants r ON r.id = i.restaurant_id
        WHERE i.plan_id = :id ORDER BY i.sequence
    """), {"id": plan_id}).mappings().all()
    p = dict(plan)
    return PlanOut(
        id=p["id"], origin=p["origin"], origin_lat=p["origin_lat"], origin_lng=p["origin_lng"], start_date=p["start_date"], days=p["days"], budget=p["budget"],
        party_size=p["party_size"], transport=p["transport"], summary=p["summary"],
        total_cost=p["total_cost"], within_budget=p["within_budget"],
        items=[dict(i) for i in items],
    )


@router.get("/{plan_id}", response_model=PlanOut)
def get_plan(plan_id: uuid.UUID, db: Session = Depends(get_db)) -> PlanOut:
    return _to_out(db, str(plan_id))
