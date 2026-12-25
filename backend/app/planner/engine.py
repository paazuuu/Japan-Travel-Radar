"""Deterministic planner engine (08_MVP6_TRAVEL_PLANNER.md).

Pure functions only — no DB, no LLM — so the itinerary math (travel time, cost,
route order, schedule) is fully unit-testable. The router supplies DB candidates;
this module never invents places (08: DBに存在しない場所の追加は禁止).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from itertools import permutations

# transport -> (km/h, yen per km, cost_is_per_person)
TRANSPORT = {
    "train": (45.0, 22.0, True),
    "car": (50.0, 18.0, False),   # fuel + rough toll, shared by the party
    "walk": (4.5, 0.0, False),
}
DETOUR = 1.3          # straight-line -> real path factor
DEFAULT_STAY_MIN = 90
START_MIN = 8 * 60            # leave at 08:00
NOON = 12 * 60
RESTAURANT_OPENS = 11 * 60
MEAL_MIN = 60
LATEST_RETURN = 22 * 60       # a day trip is home by then


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def travel_time_min(distance_m: float, transport: str) -> int:
    speed, _, _ = TRANSPORT.get(transport, TRANSPORT["train"])
    km = distance_m / 1000.0 * DETOUR
    return int(round(km / speed * 60.0))


def leg_cost(distance_m: float, transport: str, party_size: int) -> int:
    speed, per_km, per_person = TRANSPORT.get(transport, TRANSPORT["train"])
    km = distance_m / 1000.0 * DETOUR
    cost = km * per_km
    if per_person:
        cost *= party_size
    return int(round(cost))


@dataclass
class Candidate:
    id: str
    name: str
    lat: float
    lng: float
    stay_min: int = DEFAULT_STAY_MIN
    entrance: int | None = 0     # per person (the meal price for a restaurant); None = not known
    trend_score: float = 0.0
    tags: list[str] = field(default_factory=list)
    source_url: str | None = None


def order_by_nearest(origin: tuple[float, float], candidates: list[Candidate]) -> list[Candidate]:
    """Nearest-neighbour ordering starting from the origin (greedy)."""
    remaining = list(candidates)
    ordered: list[Candidate] = []
    cur = origin
    while remaining:
        nxt = min(remaining, key=lambda c: haversine_m(cur[0], cur[1], c.lat, c.lng))
        ordered.append(nxt)
        remaining.remove(nxt)
        cur = (nxt.lat, nxt.lng)
    return ordered


def order_shortest_loop(origin: tuple[float, float], candidates: list[Candidate]) -> list[Candidate]:
    """Visiting order with the shortest total trip, including the way back.

    Tries every order, which is exact and instant for the handful of stops a day
    trip has (7! = 5040); larger inputs fall back to nearest-neighbour.
    """
    if len(candidates) > 7:
        return order_by_nearest(origin, candidates)

    points = [origin] + [(c.lat, c.lng) for c in candidates]
    dist = [[haversine_m(*a, *b) for b in points] for a in points]

    def length(order: tuple[int, ...]) -> float:
        stops = (0, *order, 0)
        return sum(dist[a][b] for a, b in zip(stops, stops[1:]))

    best = min(permutations(range(1, len(points))), key=length)
    # A loop is equally long both ways round; start with the closer end.
    if best and dist[0][best[-1]] < dist[0][best[0]]:
        best = best[::-1]
    return [candidates[i - 1] for i in best]


def _hhmm(minutes: int) -> str:
    return f"{minutes // 60 % 24:02d}:{minutes % 60:02d}"


@dataclass
class PlanItem:
    sequence: int
    kind: str
    label: str
    start_time: str
    end_time: str
    estimated_cost: int | None   # None = price not known
    travel_time: int
    ref_id: str | None = None
    source_url: str | None = None


@dataclass
class PlanResult:
    items: list[PlanItem]
    transport_cost: int
    food_cost: int
    entrance_cost: int
    total_cost: int              # of what is known
    unknown_costs: int           # stops whose price is not known, so not in the total
    within_budget: bool | None   # None: no budget given, or it cannot be told
    end_min: int                 # minutes after midnight of the first day


def _leg_min(a: tuple[float, float], b: tuple[float, float], transport: str) -> int:
    return travel_time_min(haversine_m(*a, *b), transport)


def lunch_position(origin: tuple[float, float], ordered_spots: list[Candidate], transport: str) -> int:
    """After how many spots to have lunch: the break between spots nearest to noon."""
    clock, cur, best, best_gap = START_MIN, origin, 0, None
    for i, spot in enumerate(ordered_spots, 1):
        clock += _leg_min(cur, (spot.lat, spot.lng), transport) + spot.stay_min
        cur = (spot.lat, spot.lng)
        if best_gap is None or abs(clock - NOON) < best_gap:
            best, best_gap = i, abs(clock - NOON)
    return best


def build_itinerary(
    *,
    origin: tuple[float, float],
    origin_name: str,
    ordered_spots: list[Candidate],
    restaurant: Candidate | None,
    transport: str,
    party_size: int,
    budget: int | None,
) -> PlanResult:
    """Assemble a single-day itinerary with times, legs, and a budget breakdown."""
    clock, cur = START_MIN, origin
    items = [PlanItem(0, "depart", f"{origin_name} 出発", _hhmm(clock), _hhmm(clock), 0, 0)]
    transport_cost = food_cost = entrance_cost = unknown = 0

    stops: list[Candidate] = list(ordered_spots)
    if restaurant:
        stops.insert(lunch_position(origin, ordered_spots, transport), restaurant)

    for stop in stops:
        meal = stop is restaurant
        travel = _leg_min(cur, (stop.lat, stop.lng), transport)
        transport_cost += leg_cost(haversine_m(*cur, stop.lat, stop.lng), transport, party_size)
        arrive = clock + travel
        if meal:
            arrive = max(arrive, RESTAURANT_OPENS)
        clock = arrive + (MEAL_MIN if meal else stop.stay_min)
        cur = (stop.lat, stop.lng)

        cost = None if stop.entrance is None else stop.entrance * party_size
        if cost is None:
            unknown += 1
        elif meal:
            food_cost += cost
        else:
            entrance_cost += cost
        what = ("昼食" if arrive < 15 * 60 else "食事") if meal else "観光"
        items.append(PlanItem(len(items), "meal" if meal else "spot", f"{what}: {stop.name}",
                              _hhmm(arrive), _hhmm(clock), cost, travel, stop.id, stop.source_url))

    travel = _leg_min(cur, origin, transport)
    transport_cost += leg_cost(haversine_m(*cur, *origin), transport, party_size)
    clock += travel
    items.append(PlanItem(len(items), "return", f"{origin_name} 着", _hhmm(clock), _hhmm(clock), 0, travel))

    total = transport_cost + food_cost + entrance_cost
    if budget is None:
        within = None
    elif total > budget:
        within = False
    else:
        within = None if unknown else True
    return PlanResult(items, transport_cost, food_cost, entrance_cost, total, unknown, within, clock)


# Purpose keyword -> preferred spot tags (08 example: 絶景, 写真映え ...)
PURPOSE_TAGS = {
    "絶景": ["絶景", "夜景", "海", "山"],
    "景色": ["絶景", "夜景"],
    "写真": ["写真映え", "絶景"],
    "歴史": ["歴史", "文化"],
    "自然": ["自然", "海", "山"],
    "温泉": ["温泉"],
    "家族": ["家族向け"],
    "デート": ["夜景", "写真映え"],
}


def purpose_to_tags(purpose: str | None) -> list[str]:
    if not purpose:
        return []
    tags: list[str] = []
    for key, mapped in PURPOSE_TAGS.items():
        if key in purpose:
            tags.extend(mapped)
    return list(dict.fromkeys(tags))
