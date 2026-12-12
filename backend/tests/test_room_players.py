import pytest

from tests.conftest import seed_sample_catalog


def _register(client, username: str, email: str):
    res = client.post(
        "/api/auth/register",
        json={"username": username, "email": email, "password": "secret123"},
    )
    assert res.status_code == 201, res.text
    return res.json()["access_token"]


@pytest.mark.asyncio
async def test_room_players_lists_pool_by_set(client, db_session_factory, sample_csv_paths):
    await seed_sample_catalog(db_session_factory, *sample_csv_paths)
    token = _register(client, "pool_host", "pool@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    room = client.post(
        "/api/rooms",
        headers=headers,
        json={
            "team_name": "CSK",
            "starting_purse": 12000,
            "min_squad_size": 11,
            "max_squad_size": 18,
            "max_overseas": 4,
            "default_bid_timer": 12,
        },
    ).json()

    res = client.get(f"/api/rooms/{room['code'].lower()}/players", headers=headers)
    assert res.status_code == 200, res.text
    players = res.json()
    total = sum(s["total"] for s in room["set_progress"])
    assert len(players) == total > 0
    assert all(p["status"] == "PENDING" and p["sold_to_team_name"] is None for p in players)
    orders = [p["set_order"] for p in players]
    assert orders == sorted(orders)

    assert client.get("/api/rooms/ZZZZZZ/players", headers=headers).status_code == 404
    assert client.get(f"/api/rooms/{room['code']}/players").status_code in (401, 403)
