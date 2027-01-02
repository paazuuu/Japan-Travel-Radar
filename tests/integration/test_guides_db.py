"""Guides in the API: on the spot itself, in the list of a theme, and gone with a hidden spot."""

import sys
from pathlib import Path

from test_db_api import admin, client, pytestmark  # noqa: F401


def test_every_bundled_guide_reaches_its_spot(client):  # noqa: F811
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "collector"))
    import guides

    themes = {t["value"]: t["count"] for t in client.get("/api/v1/guides/themes").json()}
    bundled = guides.read()["guides"]
    for theme in ("culture", "history", "experience", "outdoors", "sports"):
        expected = {g["name"] for g in bundled if any(t.split(":")[0] == theme for t in g["topics"])}
        rows = client.get("/api/v1/guides", params={"theme": theme}).json()
        assert len(rows) == themes[theme] == len(expected)
        assert all(r["lead"] and r["prefecture"] and {t.split(":")[0] for t in r["topics"]} == {theme} for r in rows)
    assert client.get("/api/v1/guides", params={"theme": "x:y"}).status_code == 422
    assert client.get("/api/v1/guides", params={"theme": "nothing"}).json() == []


def test_a_page_that_was_not_opened_is_told_apart(client):  # noqa: F811
    place = next(r for r in client.get("/api/v1/guides?theme=experience").json() if "TechnoBird" in r["name"])
    assert [s["opened"] for s in client.get(f"/api/v1/spots/{place['id']}").json()["guide"]["sources"]] == [False]
    place = next(r for r in client.get("/api/v1/guides?theme=outdoors").json() if "くつわ池" in r["name"])
    assert [s["opened"] for s in client.get(f"/api/v1/spots/{place['id']}").json()["guide"]["sources"]] == [False, True]


def test_a_guide_is_shown_with_its_spot_and_hidden_with_it(client, admin):  # noqa: F811
    place = next(r for r in client.get("/api/v1/guides?theme=culture").json() if r["name"] == "大阪コリアタウン")
    spot = client.get(f"/api/v1/spots/{place['id']}").json()
    assert {"百済門", "御幸森天神宮"} <= {h["name"] for h in spot["guide"]["highlights"]}
    assert "猪飼野" in spot["guide"]["story"] and "Ikaino" in spot["guide"]["story_en"] and spot["guide"]["sources"][0]["url"].startswith("https://")
    plain = client.get("/api/v1/search", params={"q": "通天閣"}).json()[0]
    assert client.get(f"/api/v1/spots/{plain['id']}").json()["guide"] is None
    try:
        assert admin("PATCH", f"/api/v1/admin/spots/{place['id']}", json={"status": "hidden"}).status_code == 200
        assert place["name"] not in [r["name"] for r in client.get("/api/v1/guides?theme=culture").json()]
    finally:
        admin("PATCH", f"/api/v1/admin/spots/{place['id']}", json={"status": "published"})
