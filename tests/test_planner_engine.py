"""MVP6: planner engine unit tests (no DB / no LLM)."""

import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

os.environ.setdefault("DATABASE_URL", "postgresql://x:x@127.0.0.1:1/none")

from app.planner import engine  # noqa: E402


def test_travel_time_and_cost_scale_with_transport():
    d = 45000  # 45 km straight line
    assert engine.travel_time_min(d, "walk") > engine.travel_time_min(d, "train")
    assert engine.leg_cost(d, "walk", 2) == 0
    # train cost is per-person
    assert engine.leg_cost(d, "train", 2) == 2 * engine.leg_cost(d, "train", 1)


def test_purpose_to_tags():
    assert "絶景" in engine.purpose_to_tags("絶景が見たい")
    assert engine.purpose_to_tags(None) == []
    # every theme the site offers can be asked for by its own name
    for tag in ("絶景", "写真映え", "夜景", "桜", "紅葉", "花", "歴史", "文化", "自然", "温泉", "海", "山", "家族向け"):
        assert engine.purpose_to_tags(tag)[0] == tag
    assert engine.purpose_to_tags("和歌山の花火") == []


def test_purpose_to_kind():
    def fits(purpose, name):
        return bool(re.search(engine.purpose_to_kind(purpose), name))

    assert fits("お寺めぐり", "鹿苑寺（金閣寺）") and not fits("お寺", "寺町通")
    assert fits("お城", "大阪城") and fits("城", "竹田城跡") and not fits("お城", "城南宮")
    assert engine.purpose_to_kind("絶景") is None and engine.purpose_to_kind(None) is None


HOME = (34.70, 135.50)


def _trip(**kw):
    return engine.Trip(**{"origin": HOME, "origin_name": "大阪", "transport": "train", "party_size": 2, **kw})


def _spot(id, km=0.0, **kw):
    """A place `km` kilometres north of home."""
    return engine.Candidate(id, id, HOME[0] + km / 111.2, HOME[1], **kw)


def test_costs_add_up_and_the_day_is_in_order():
    spots = [_spot("城", 2, entrance=600), _spot("寺", 30, entrance=400, stay_min=60)]
    food = _spot("海鮮", 3, entrance=2000)
    res = engine.build_itinerary(_trip(budget=20000, meals={"城": [food], "寺": [food]}), spots)
    assert [i.kind for i in res.items] == ["depart", "spot", "spot", "meal", "return"]
    assert (res.entrance_cost, res.food_cost) == (2000, 4000)
    assert res.total_cost == res.transport_cost + res.food_cost + res.entrance_cost
    assert res.within_budget is True
    times = [t for i in res.items for t in (i.start_time, i.end_time)]
    assert times[0] == "08:00" and times == sorted(times)


def test_unknown_price_is_not_free():
    known, unknown = _spot("a", 1, entrance=500), _spot("b", 2, entrance=None)
    assert engine.build_itinerary(_trip(budget=100_000), [known]).within_budget is True
    res = engine.build_itinerary(_trip(budget=100_000), [known, unknown])
    assert res.items[2].estimated_cost is None
    assert (res.entrance_cost, res.unknown_costs, res.within_budget) == (1000, 1, None)
    assert res.planning_cost == res.total_cost + 2 * engine.UNKNOWN_PRICE_RESERVE
    assert engine.build_itinerary(_trip(budget=1), [known, unknown]).within_budget is False
    assert engine.build_itinerary(_trip(), [known]).within_budget is None


def test_lunch_is_at_the_break_nearest_noon():
    spots = [_spot(str(i), i / 100, stay_min=m) for i, m in enumerate((170, 240, 60))]
    food = _spot("店", entrance=1000)
    res = engine.build_itinerary(_trip(meals={s.id: [food] for s in spots}), spots)
    meal = next(i for i in res.items if i.kind == "meal")
    assert meal.sequence == 2 and meal.start_time == "11:00"  # waits until restaurants open


def test_lunch_somewhere_nearby_when_no_restaurant_suits():
    spots = [_spot("a", 1, stay_min=200), _spot("b", 120, stay_min=120)]
    late = _spot("遠い店", 120, entrance=1000)
    nearby = _spot("aの近くで", 1, entrance=1500, assumed=True, anywhere=True)
    meals = {"a": [nearby], "b": [late]}
    res = engine.build_itinerary(_trip(meals=meals), spots)
    (meal,) = [i for i in res.items if i.kind == "meal"]
    assert (meal.label, meal.ref_id, meal.cost_assumed, res.food_cost) == ("昼食: aの近くで", None, True, 3000)
    near = _spot("近い店", 1, entrance=1000)
    res = engine.build_itinerary(_trip(meals={"a": [nearby, near], "b": []}), spots)
    assert [i.label for i in res.items if i.kind == "meal"] == ["昼食: 近い店"]


def test_days_are_split_and_end_in_time():
    spots = [_spot(f"s{i}", 5 * i, stay_min=120) for i in range(1, 7)]
    foods = {s.id: [_spot("店1", 1), _spot("店2", 2)] for s in spots}
    res = engine.build_itinerary(_trip(days=2, meals=foods), spots)
    days = [[i for i in res.items if i.day == d] for d in (1, 2)]
    assert [sum(i.kind == "spot" for i in d) for d in days] == [3, 3]
    assert days[0][-1].kind == "stay" and days[0][-1].end_time <= "20:00"
    assert days[1][0].start_time == "09:00" and days[1][0].label.startswith(days[0][-1].label.split(" 周辺")[0])
    assert days[1][-1].kind == "return" and days[1][-1].end_time <= "22:00"
    assert res.unknown_costs == 0                    # nights are left out, not "unknown"
    assert len({i.ref_id for i in res.items if i.kind == "meal"}) == 2  # another restaurant each day


def test_what_does_not_fit_the_day_is_refused():
    assert engine.build_itinerary(_trip(), [_spot("遠い", 400)]) is None
    assert engine.build_itinerary(_trip(), [_spot(str(i), i, stay_min=300) for i in range(3)]) is None
    assert engine.build_itinerary(_trip(days=2), [_spot("a", 1)]) is None  # nothing for the second day
    assert engine.choose(_trip(days=2), [_spot("a", 1)]) is None


def test_choice_follows_the_ranking_when_money_allows():
    ranked = [_spot(n, k, entrance=e, match=m) for n, k, e, m in
              (("塔", 5, 3000, 1), ("山", 6, 0, 1), ("池", 1, 0, 0), ("庭", 2, 100, 0))]
    for budget in (None, 50_000):
        got = engine.choose(_trip(budget=budget, spots_per_day=2), ranked)
        assert {s.id for s in got.plan.spots} == {"塔", "山"} and not got.adjusted


def test_choice_is_adjusted_to_the_budget():
    ranked = [_spot(n, k, entrance=e, match=m) for n, k, e, m in
              (("塔", 5, 3000, 1), ("山", 6, 0, 1), ("謎", 1, None, 0), ("庭", 2, 100, 0))]
    got = engine.choose(_trip(budget=1500, spots_per_day=2), ranked)
    # The dear one goes, and so does the one that might turn out dear.
    assert {s.id for s in got.plan.spots} == {"山", "庭"}
    assert got.adjusted and got.plan.within_budget is True


def test_cheaper_lunch_is_used_when_needed():
    spot = _spot("山", 5, match=1)
    meals = {"山": [_spot("高い", 5, entrance=5000), _spot("安い", 6, entrance=800)]}
    label = lambda budget: next(i.label for i in engine.choose(
        _trip(budget=budget, spots_per_day=1, meals=meals), [spot]).plan.items if i.kind == "meal")
    assert "高い" in label(None) and "安い" in label(4000)


def test_impossible_budget_gives_the_cheapest_plan_and_says_so():
    ranked = [_spot("塔", 5, entrance=3000, match=1), _spot("庭", 2, entrance=100)]
    got = engine.choose(_trip(budget=10), ranked)
    assert [s.id for s in got.plan.spots] == ["庭"]
    assert got.adjusted and got.plan.within_budget is False


def test_order_is_close_to_the_shortest_loop():
    import random
    from itertools import permutations

    def length(order):
        pts = [HOME, *(c.point for c in order), HOME]
        return sum(engine.haversine_m(*a, *b) for a, b in zip(pts, pts[1:]))

    assert engine.order_shortest_loop(HOME, []) == []
    rng = random.Random(1)
    for n in (3, 5, 7):
        for _ in range(5):
            cands = [engine.Candidate(str(i), str(i), 34.7 + rng.random(), 135.5 + rng.random()) for i in range(n)]
            got = engine.order_shortest_loop(HOME, cands)
            assert sorted(c.id for c in got) == sorted(c.id for c in cands)
            best = min(map(length, permutations(cands)))
            assert length(got) <= best * (1.0001 if n <= 5 else 1.1)


def _names(plan):
    return {s.id for s in plan.spots}


def test_a_day_in_one_area_beats_famous_places_far_away():
    near = [_spot(f"近{i}", i, trend_score=55) for i in range(1, 4)]
    far = [_spot("遠1", 40, trend_score=85), _spot("遠2", -40, trend_score=85), _spot("遠3", 45, trend_score=80)]
    assert _names(engine.choose(_trip(), far + near).plan) == {"近1", "近2", "近3"}
    # what is close together is worth going to, if there is little at home
    assert _names(engine.choose(_trip(), [_spot("遠1", 25, trend_score=85), _spot("遠2", 26, trend_score=85),
                                          _spot("遠3", 27, trend_score=85), *(_spot(f"無名{i}", 5 * i, trend_score=20) for i in range(1, 4))]).plan) == {"遠1", "遠2", "遠3"}


def test_among_well_known_places_the_nearer_ones():
    near = [_spot(f"近{i}", i, trend_score=95) for i in range(1, 4)]
    far = [_spot(f"遠{i}", 30 + i, trend_score=150) for i in range(1, 4)]
    assert _names(engine.choose(_trip(), far + near).plan) == {"近1", "近2", "近3"}


def test_what_was_asked_for_still_comes_before_what_is_near():
    asked = _spot("滝", 40, match=1, trend_score=50)
    near = [_spot(f"近{i}", i, trend_score=60) for i in range(1, 4)]
    assert "滝" in _names(engine.choose(_trip(), [asked, *near]).plan)


def test_a_better_known_place_next_door_is_not_passed_over():
    spots = [_spot("大仏", 1, trend_score=68), _spot("公園", 1.2, trend_score=57), _spot("博物館", 0.8, trend_score=55),
             _spot("町", 0.3, trend_score=53), *(_spot(f"都{i}", 32 + i, trend_score=80) for i in range(3))]
    for trip in (_trip(), _trip(budget=20_000)):
        assert _names(engine.choose(trip, spots).plan) == {"大仏", "公園", "博物館"}


def test_when_money_is_tight_known_prices_come_first():
    spots = [_spot("塔", 1, entrance=None, trend_score=60), *(_spot(f"寺{i}", 1 + i, entrance=300, trend_score=55) for i in range(3)),
             _spot("高い", 1, entrance=9000, trend_score=90)]
    assert "塔" not in _names(engine.choose(_trip(budget=5000), spots).plan)
    assert {"塔", "高い"} <= _names(engine.choose(_trip(budget=50_000), spots).plan)   # enough to spare for a surprise


def test_a_lunch_we_can_name_is_worth_a_short_detour():
    spots = [_spot("a", 1, trend_score=55), _spot("b", 2, trend_score=55), _spot("c", 3, trend_score=55), _spot("店の隣", 6, trend_score=55)]
    meals = {s.id: [_spot(f"{s.id}の近くで", 2, entrance=1500, assumed=True, anywhere=True)] for s in spots}
    meals["店の隣"].append(_spot("店", 6, entrance=1000))
    plan = engine.choose(_trip(meals=meals), spots).plan
    assert "店の隣" in _names(plan) and any(i.ref_id == "店" for i in plan.items)
