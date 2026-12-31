"""What was asked for is what the plan goes to."""

import pytest

from test_db_api import client, pytestmark  # noqa: F401


@pytest.mark.parametrize("origin", ["大阪", "神戸", "姫路", "奈良", "和歌山"])
def test_a_trip_for_history_goes_to_no_science_or_art_museum(client, origin):  # noqa: F811
    plan = client.post("/api/v1/planner/generate", json={"origin": origin, "purpose": "歴史", "days": 1, "budget": 10000}).json()
    names = [i["label"] for i in plan["items"] if i["kind"] == "spot"]
    assert len(names) == 3 and not [n for n in names if "科学館" in n or "美術館" in n or "昆虫館" in n]
