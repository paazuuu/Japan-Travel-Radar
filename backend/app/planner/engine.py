"""Deterministic planner engine (08_MVP6_TRAVEL_PLANNER.md).

Pure functions only — no DB, no LLM — so the itinerary math (travel time, cost,
route order, days, schedule, what fits a budget) is fully unit-testable. The
router supplies DB candidates; this module never invents places
(08: DBに存在しない場所の追加は禁止).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from itertools import permutations, product

# transport -> (km/h, yen per km, cost_is_per_person)
TRANSPORT = {
    "train": (45.0, 22.0, True),
    "car": (50.0, 18.0, False),   # fuel + rough toll, shared by the party
    "walk": (4.5, 0.0, False),
}
DETOUR = 1.3          # straight-line -> real path factor
DEFAULT_STAY_MIN = 90
START_MIN = 8 * 60            # leave home at 08:00
NEXT_DAY_START = 9 * 60       # and the place you slept at 09:00
NOON = 12 * 60
RESTAURANT_OPENS = 11 * 60
LATE_LUNCH = 14 * 60 + 30     # better anywhere nearby than a known restaurant later than this
LAST_LUNCH = 15 * 60
MEAL_MIN = 60
LONGEST_WAIT = 60             # for a place to open
LATEST_CHECKIN = 20 * 60      # where the night is spent
LATEST_RETURN = 22 * 60       # back home
TRAVEL_WEIGHT = 0.6           # popularity points that a minute on the way has to be worth
WELL_KNOWN = 90.0             # popular enough: beyond this, only how near it is counts
LUNCH_POINTS = 10             # for a lunch at a restaurant we can name
AREAS_TRIED = 6
EXCHANGED_UP_TO = 6           # places in a trip
# Set aside per person for a price nobody knows, so that choosing places for a
# budget does not favour them. Never shown and never part of the total.
UNKNOWN_PRICE_RESERVE = 1000

Point = tuple[float, float]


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


@dataclass(eq=False)
class Candidate:
    id: str
    name: str
    lat: float
    lng: float
    stay_min: int = DEFAULT_STAY_MIN
    entrance: int | None = 0     # per person (the meal price for a restaurant); None = not known
    assumed: bool = False        # `entrance` is what was set aside for lunch, not the restaurant's price
    anywhere: bool = False       # no restaurant we know: lunch wherever there is something nearby
    match: int = 0               # how many of the wanted tags it has
    trend_score: float = 0.0
    tags: list[str] = field(default_factory=list)
    source_url: str | None = None
    # Opening times for each day of the trip, in minutes; a day (or all) None = not known.
    hours: list[tuple[tuple[int, int], ...] | None] | None = None

    @property
    def point(self) -> Point:
        return self.lat, self.lng

    def visit(self, day: int, arrive: int, stay: int) -> int | None:
        """When a visit can begin on this day, waiting a little if need be; None if it cannot."""
        times = self.hours[day - 1] if self.hours else None
        if times is None:
            return arrive
        for opens, closes in times:
            begin = max(arrive, opens)
            if begin + stay <= closes:
                return begin if begin - arrive <= LONGEST_WAIT else None
        return None


def _distances(origin: Point, candidates: list[Candidate]) -> list[list[float]]:
    points = [origin] + [c.point for c in candidates]
    return [[haversine_m(*a, *b) for b in points] for a in points]


def order_shortest_loop(origin: Point, candidates: list[Candidate]) -> list[Candidate]:
    """Visiting order with the shortest total trip, including the way back.

    Exact for up to 5 stops; longer trips start from nearest-neighbour and are
    untangled by reversing stretches (2-opt) until that no longer helps.
    """
    n = len(candidates)
    dist = _distances(origin, candidates)
    if n <= 5:
        def length(order: tuple[int, ...]) -> float:
            stops = (0, *order, 0)
            return sum(dist[a][b] for a, b in zip(stops, stops[1:]))

        best = list(min(permutations(range(1, n + 1)), key=length))
    else:
        left, best, cur = set(range(1, n + 1)), [], 0
        while left:
            cur = min(left, key=dist[cur].__getitem__)
            left.remove(cur)
            best.append(cur)
        improved = True
        while improved:
            improved = False
            for i in range(n - 1):
                before = best[i - 1] if i else 0
                for j in range(i + 1, n):
                    after = best[j + 1] if j + 1 < n else 0
                    gain = dist[before][best[i]] + dist[best[j]][after] - dist[before][best[j]] - dist[best[i]][after]
                    if gain > 1e-6:
                        best[i:j + 1] = best[i:j + 1][::-1]
                        improved = True
    # A loop is equally long both ways round; start with the closer end.
    if best and dist[0][best[-1]] < dist[0][best[0]]:
        best.reverse()
    return [candidates[i - 1] for i in best]


def _day_start(day: int) -> int:
    return START_MIN if day == 1 else NEXT_DAY_START


def _hhmm(minutes: int) -> str:
    return f"{minutes // 60 % 24:02d}:{minutes % 60:02d}"


@dataclass
class PlanItem:
    sequence: int
    day: int
    kind: str                    # depart / spot / meal / stay / return
    label: str
    start_time: str
    end_time: str
    estimated_cost: int | None   # None = price not known
    travel_time: int
    ref_id: str | None = None
    source_url: str | None = None
    cost_assumed: bool = False


@dataclass
class PlanResult:
    items: list[PlanItem]
    spots: list[Candidate]
    transport_cost: int
    food_cost: int
    entrance_cost: int
    total_cost: int              # of what is known, without the nights
    unknown_costs: int           # stops whose price is not known, so not in the total
    within_budget: bool | None   # None: no budget given, or it cannot be told
    planning_cost: int           # the total plus the reserve for unknown prices


@dataclass
class Trip:
    """What was asked for. `meals`: spot id -> restaurants near that spot."""
    origin: Point
    origin_name: str
    transport: str
    party_size: int = 1
    budget: int | None = None
    days: int = 1
    spots_per_day: int = 3
    meals: dict[str, list[Candidate]] = field(default_factory=dict)

    def leg(self, a: Point, b: Point) -> tuple[int, int]:
        d = haversine_m(*a, *b)
        return travel_time_min(d, self.transport), leg_cost(d, self.transport, self.party_size)

    def price(self, c: Candidate) -> int:
        """For choosing between places: an unknown price counts as the reserve."""
        return (UNKNOWN_PRICE_RESERVE if c.entrance is None else c.entrance) * self.party_size


@dataclass
class _Stop:
    place: Candidate
    meal: bool
    arrive: int
    leave: int
    travel: int
    fare: int


def _walk(trip: Trip, start: Point, day: int, stops: list[Candidate], lunch: Candidate | None) -> list[_Stop] | None:
    """Go through the stops in this order; None if one is not open when we are there."""
    out, clock, cur = [], _day_start(day), start
    for place in stops:
        travel, fare = trip.leg(cur, place.point)
        meal = place is lunch
        stay = MEAL_MIN if meal else place.stay_min
        arrive = place.visit(day, max(clock + travel, RESTAURANT_OPENS) if meal else clock + travel, stay)
        if arrive is None:
            return None
        clock, cur = arrive + stay, place.point
        out.append(_Stop(place, meal, arrive, clock, travel, fare))
    return out


def _day(trip: Trip, start: Point, day: int, spots: list[Candidate], cheap: bool,
         used: set[str]) -> list[_Stop] | None:
    """One day's stops, with lunch at the break between spots nearest to noon.

    If nothing is open for lunch there, the next nearest break; then wherever there
    is something nearby, if the trip allows for that; else no lunch.
    """
    clock, cur = _day_start(day), start
    breaks = []
    for i, spot in enumerate(spots):
        clock += trip.leg(cur, spot.point)[0] + spot.stay_min
        cur = spot.point
        breaks.append((abs(clock - NOON), i))

    late = None
    for anywhere, (_, after) in product((False, True), sorted(breaks)[:2]):
        before = spots[after]
        following = spots[after + 1] if after + 1 < len(spots) else before
        options = {r.id: r for s in (before, following) for r in trip.meals.get(s.id, [])
                   if r.anywhere == anywhere and r.id not in used}

        def detour(r: Candidate) -> float:
            return haversine_m(*before.point, *r.point) + haversine_m(*r.point, *following.point)

        def cost(r: Candidate) -> int:
            return trip.price(r) + trip.leg(before.point, r.point)[1] + trip.leg(r.point, following.point)[1]

        for lunch in sorted(options.values(), key=(lambda r: (cost(r), detour(r))) if cheap else detour):
            if out := _walk(trip, start, day, [*spots[:after + 1], lunch, *spots[after + 1:]], lunch):
                if next(s.arrive for s in out if s.meal) <= LATE_LUNCH:
                    return out
                late = late or out
                break
    return late or _walk(trip, start, day, spots, None)


def _split(trip: Trip, ordered: list[Candidate], cheap: bool, memo: dict) -> list[list[Candidate]] | None:
    """Cut the route into days that all end in time, as evenly as possible."""
    n = len(ordered)
    # best[i] = (cost, cuts) for the first i spots spread over the days so far
    best: dict[int, tuple[float, list[int]]] = {0: (0.0, [])}
    for day in range(1, trip.days + 1):
        last, nxt = day == trip.days, {}
        for i, (cost, cuts) in best.items():
            for j in range(i + 1, min(i + trip.spots_per_day, n) + 1):
                if last and j != n:
                    continue
                key = (ordered[i - 1].id if i else "", day, last, *(s.id for s in ordered[i:j]))
                if key not in memo:
                    start = ordered[i - 1].point if i else trip.origin
                    stops = _day(trip, start, day, ordered[i:j], cheap, set())
                    memo[key] = None
                    if stops:
                        end = stops[-1].leave
                        if last:
                            end += trip.leg(stops[-1].place.point, trip.origin)[0]
                        if end <= (LATEST_RETURN if last else LATEST_CHECKIN):
                            memo[key] = (end - _day_start(day)) ** 2
                if memo[key] is not None and (j not in nxt or cost + memo[key] < nxt[j][0]):
                    nxt[j] = (cost + memo[key], [*cuts, j])
        best = nxt
    if n not in best:
        return None
    cuts = [0, *best[n][1]]
    return [ordered[a:b] for a, b in zip(cuts, cuts[1:])]


def build_itinerary(trip: Trip, spots: list[Candidate], *, cheap_meals: bool = False,
                    memo: dict | None = None) -> PlanResult | None:
    """Times, legs and costs for visiting exactly these spots; None if they do not fit the days."""
    memo = {} if memo is None else memo
    ordered = order_shortest_loop(trip.origin, spots)
    # The other way round is as short, and may suit the opening hours better.
    days = _split(trip, ordered, cheap_meals, memo) or _split(trip, ordered[::-1], cheap_meals, memo)
    if not days:
        return None
    items: list[PlanItem] = []
    transport = food = entrance = reserve = unknown = 0
    used: set[str] = set()
    cur, cur_name = trip.origin, trip.origin_name

    def add(day: int, kind: str, label: str, start: int, end: int, cost: int | None, travel: int,
            place: Candidate | None = None) -> None:
        items.append(PlanItem(len(items), day, kind, label, _hhmm(start), _hhmm(end), cost, travel,
                              place and not place.anywhere and place.id or None, place and place.source_url,
                              bool(place and place.assumed)))

    for day, todays in enumerate(days, 1):
        clock = _day_start(day)
        add(day, "depart", f"{cur_name} 出発", clock, clock, 0, 0)
        stops = _day(trip, cur, day, todays, cheap_meals, used)
        if not stops:
            return None
        for stop in stops:
            place, clock, cur = stop.place, stop.leave, stop.place.point
            transport += stop.fare
            cost = None if place.entrance is None else place.entrance * trip.party_size
            if cost is None:
                unknown += 1
                reserve += trip.price(place)
            elif stop.meal:
                food += cost
            else:
                entrance += cost
            if stop.meal:
                used.add(place.id)
            what = ("昼食" if stop.arrive < LAST_LUNCH else "食事") if stop.meal else "観光"
            add(day, "meal" if stop.meal else "spot", f"{what}: {place.name}",
                stop.arrive, stop.leave, cost, stop.travel, place)
        if day < trip.days:
            cur_name = f"{todays[-1].name} 周辺"
            if stop.meal:  # sleep where the sightseeing ended, not at the restaurant
                travel, fare = trip.leg(cur, todays[-1].point)
                transport, clock, cur = transport + fare, clock + travel, todays[-1].point
            else:
                travel = 0
            add(day, "stay", f"{cur_name}に宿泊", clock, clock, None, travel)
        else:
            travel, fare = trip.leg(cur, trip.origin)
            transport += fare
            clock += travel
            add(day, "return", f"{trip.origin_name} 着", clock, clock, 0, travel)
        # Restaurants already used on another day can make this one run later than _split saw.
        if clock > (LATEST_CHECKIN if day < trip.days else LATEST_RETURN):
            return None

    total = transport + food + entrance
    if trip.budget is None:
        within = None
    elif total > trip.budget:
        within = False
    else:
        within = None if unknown else True
    return PlanResult(items, [s for d in days for s in d], transport, food, entrance, total, unknown,
                      within, total + reserve)


def _shorter(trip: Trip, spots: int) -> Trip:
    """Until there is a place for every day, what there is gets checked as a shorter trip."""
    return trip if spots >= trip.days else replace(trip, days=spots)


def _fill(trip: Trip, order: list[Candidate], cheap_meals: bool, budget: int | None) -> PlanResult | None:
    """Take places in this order, keeping each one that still fits the time and the budget."""
    memo: dict = {}
    chosen: list[Candidate] = []
    result = None
    for spot in order:
        trial = _shorter(trip, len(chosen) + 1)
        plan = build_itinerary(trial, [*chosen, spot], cheap_meals=cheap_meals,
                               memo=memo if trial is trip else None)
        if plan and (budget is None or plan.planning_cost <= budget):
            chosen.append(spot)
            result = plan if trial is trip else None
            if len(chosen) == trip.days * trip.spots_per_day:
                break
    return result


def _cheapest(trip: Trip, spots: list[Candidate]) -> PlanResult | None:
    """One place a day, each time adding whichever costs least."""
    chosen: list[Candidate] = []
    result = None
    for n in range(1, trip.days + 1):
        trial, memo = _shorter(trip, n), {}
        plans = [(p, s) for s in spots if s not in chosen
                 if (p := build_itinerary(trial, [*chosen, s], cheap_meals=True, memo=memo))]
        if not plans:
            return None
        result, spot = min(plans, key=lambda x: x[0].planning_cost)
        chosen.append(spot)
    return result


@dataclass
class Choice:
    plan: PlanResult
    adjusted: bool       # not the first choice, because of the budget


def choose(trip: Trip, ranked: list[Candidate]) -> Choice | None:
    """The best plan from `ranked` (most suitable first) that fits the days and the budget.

    Without any that fits the budget, the cheapest there is; None if nothing fits the days.
    """
    target = trip.days * trip.spots_per_day
    wanted = min(target, sum(c.match > 0 for c in ranked))

    def worth(c: Candidate) -> float:
        return min(c.trend_score, WELL_KNOWN)

    def quality(p: PlanResult) -> tuple:
        named = sum(i.kind == "meal" and i.ref_id is not None for i in p.items)
        # An unknown price may turn out to be a few times the reserve. When money is
        # tight and that would break the budget, a plan that is sure to fit is better.
        reserve = p.planning_cost - p.total_cost
        doubtful = tight and p.unknown_costs > 0 and p.total_cost + 3 * reserve > trip.budget
        return (sum(s.match > 0 for s in p.spots), len(p.spots), not doubtful,
                sum(map(worth, p.spots)) - TRAVEL_WEIGHT * sum(i.travel_time for i in p.items)
                + LUNCH_POINTS * named)

    def near(c: Candidate) -> float:
        return haversine_m(*trip.origin, *c.point)

    def cost(c: Candidate) -> int:
        return trip.price(c) + 2 * trip.leg(trip.origin, c.point)[1]

    def search(orders: list[list[Candidate]], budget: int | None, meals: tuple[bool, ...]) -> PlanResult | None:
        best = None
        for cheap in meals:
            for order in orders:
                plan = _fill(trip, order, cheap, budget)
                if plan and (best is None or quality(plan) > quality(best)):
                    best = plan
            if best and quality(best)[:2] == (wanted, target):
                return best
        return best

    def improve(plan: PlanResult, budget: int | None, cheap: bool) -> PlanResult:
        """Exchange one place at a time for as long as that makes a better trip."""
        if len(plan.spots) > EXCHANGED_UP_TO:
            return plan   # many days: slow to try out, and there is time for the road
        memo: dict = {}
        for _ in range(3):
            before = plan
            for old in before.spots:
                rest = [s for s in plan.spots if s is not old]
                for new in ranked:
                    if new in plan.spots or len(rest) == len(plan.spots):
                        continue
                    trial = build_itinerary(trip, [*rest, new], cheap_meals=cheap, memo=memo)
                    if trial and (budget is None or trial.planning_cost <= budget) and quality(trial) > quality(plan):
                        plan, rest = trial, [s for s in trial.spots if s is not new]
            if plan is before:
                break
        return plan

    def around(first: Candidate) -> list[Candidate]:
        """This place, then what is worth going on to from there."""
        return [first] + sorted((c for c in ranked if c is not first), key=lambda c: (
            -min(c.match, 1), TRAVEL_WEIGHT * trip.leg(first.point, c.point)[0] - worth(c)))

    # Going for the best known first can use up the day on the road, taking the
    # nearest first ends in places nobody goes to; `handy` is in between.
    handy = sorted(ranked, key=lambda c: (-min(c.match, 1), near(c) / 1000 - worth(c)))
    by_distance = sorted(ranked, key=lambda c: (-min(c.match, 1), near(c)))
    # A day in one area beats three famous places in three prefectures.
    worth_it = sorted(ranked, key=lambda c: (
        -min(c.match, 1), 2 * TRAVEL_WEIGHT * trip.leg(trip.origin, c.point)[0] - worth(c)))
    areas = [around(c) for c in worth_it[:AREAS_TRIED]]
    tight = False
    first = search([ranked, handy, by_distance, *areas], None, (False,))
    if first is None:
        return None
    first = improve(first, None, False)
    if trip.budget is None or first.planning_cost <= trip.budget:
        return Choice(first, False)
    tight = True
    least = _cheapest(trip, ranked) or first
    by_cost = sorted(ranked, key=lambda c: (-min(c.match, 1), cost(c)))
    around_least = sorted(ranked, key=lambda c: (c not in least.spots, -min(c.match, 1), cost(c)))
    fitting = search([ranked, handy, by_distance, *areas, by_cost, sorted(ranked, key=cost), around_least],
                     trip.budget, (False, True))
    if fitting:
        return Choice(max(improve(fitting, trip.budget, False), improve(fitting, trip.budget, True), key=quality), True)
    return Choice(min(least, first, key=lambda p: p.planning_cost), True)


# Purpose keyword -> preferred spot tags, the one asked for by name first
# (08 example: 絶景, 写真映え ...)
PURPOSE_TAGS = {
    "絶景": ["絶景", "夜景", "海", "山"],
    "景色": ["絶景", "夜景"],
    "眺め": ["絶景", "夜景"],
    "夜景": ["夜景"],
    "イルミ": ["夜景"],
    "写真": ["写真映え", "絶景"],
    "映え": ["写真映え", "絶景"],
    "歴史": ["歴史", "文化"],
    "文化": ["文化"],
    "アート": ["文化"],
    "自然": ["自然", "海", "山"],
    "海": ["海"],
    "山": ["山"],
    "ハイキング": ["山", "自然"],
    "桜": ["桜"],
    "紅葉": ["紅葉"],
    "花": ["花"],
    "温泉": ["温泉"],
    "家族": ["家族向け"],
    "子ども": ["家族向け"],
    "子供": ["家族向け"],
    "親子": ["家族向け"],
    "デート": ["夜景", "写真映え"],
    "カップル": ["夜景", "写真映え"],
}
_END = r"($|[ 　（(・])"
# Kinds of place, told by how the name ends (PostgreSQL regular expressions).
PURPOSE_KINDS = {
    "神社": r"(神社|大社|神宮|天満宮|八幡宮|東照宮)" + _END,
    "寺": r"(寺|院)" + _END,
    "城": r"城(跡|址|天守閣?|公園)?" + _END,
    "美術館": r"美術館",
    "博物館": r"(博物館|資料館|ミュージアム)",
    "水族館": r"(水族館|海遊館)",
    "動物": r"(動物園|アドベンチャーワールド|サファリ)",
    "遊園地": r"(遊園地|パーク|ランド)" + _END,
    "庭園": r"(庭園|御苑|離宮)",
    "公園": r"公園",
    "滝": r"滝" + _END,
    "展望": r"(展望|タワー|スカイビル)",
    "タワー": r"(展望|タワー|スカイビル)",
    "市場": r"(市場|商店街)",
}
# Words with a keyword in them that mean something else.
_OTHER = ("和歌山", "花火", "海外", "海鮮")


def purpose_to_tags(purpose: str | None) -> list[str]:
    asked = purpose or ""
    for word in _OTHER:
        asked = asked.replace(word, "")
    return list(dict.fromkeys(tag for key, tags in PURPOSE_TAGS.items() if key in asked for tag in tags))


def purpose_to_kind(purpose: str | None) -> str | None:
    """A pattern for the names of the kinds of place asked for, e.g. お寺."""
    found = [pattern for key, pattern in PURPOSE_KINDS.items() if key in (purpose or "")]
    return "|".join(dict.fromkeys(found)) or None
