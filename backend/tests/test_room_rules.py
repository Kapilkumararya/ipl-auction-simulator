import pytest

from tests.conftest import seed_sample_catalog

GOOD_RULES = {
    "starting_purse": 12000,
    "min_squad_size": 11,
    "max_squad_size": 25,
    "max_overseas": 8,
    "default_bid_timer": 20,
}
FRANCHISES = ["CSK", "MI", "GT", "RCB", "SRH", "KKR", "DC", "PBKS", "LSG", "RR"]


def _user(client, name: str) -> dict:
    res = client.post(
        "/api/auth/register",
        json={"username": name, "email": f"{name}@example.com", "password": "secret123"},
    )
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _create(client, headers, team="CSK", **overrides):
    return client.post("/api/rooms", headers=headers, json={"team_name": team, **GOOD_RULES, **overrides})


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"starting_purse": 20050}, "between ₹50 Cr and ₹200 Cr"),
        ({"starting_purse": 4950}, "between ₹50 Cr and ₹200 Cr"),
        ({"starting_purse": 12010}, "steps of ₹0.5 Cr"),
        ({"min_squad_size": 10}, "between 11 and 18"),
        ({"min_squad_size": 19}, "between 11 and 18"),
        ({"min_squad_size": 15, "max_squad_size": 14}, "Max squad must be between the min squad (15)"),
        ({"max_squad_size": 26}, "and 25 players"),
        ({"max_overseas": 3}, "between 4 and 8"),
        ({"max_overseas": 9}, "between 4 and 8"),
        ({"default_bid_timer": 9}, "between 10 and 60 seconds"),
        ({"default_bid_timer": 61}, "between 10 and 60 seconds"),
        ({"team": "Mumbai Indians"}, "Pick one of the 10 franchises"),
    ],
)
async def test_create_room_rejects_out_of_range_rules(
    client, db_session_factory, sample_csv_paths, overrides, message
):
    await seed_sample_catalog(db_session_factory, *sample_csv_paths)
    host = _user(client, "host")
    res = _create(client, host, **overrides)
    assert res.status_code == 400, res.text
    assert message in res.json()["detail"]


@pytest.mark.asyncio
async def test_limits_at_the_edges_are_accepted(client, db_session_factory, sample_csv_paths):
    await seed_sample_catalog(db_session_factory, *sample_csv_paths)
    host = _user(client, "host")
    res = _create(
        client,
        host,
        team="rcb",
        starting_purse=20000,
        min_squad_size=18,
        max_squad_size=18,
        max_overseas=4,
        default_bid_timer=60,
    )
    assert res.status_code == 201, res.text
    assert res.json()["participants"][0]["team_name"] == "RCB"


@pytest.mark.asyncio
async def test_one_franchise_per_team_and_room_caps_at_ten(
    client, db_session_factory, sample_csv_paths
):
    await seed_sample_catalog(db_session_factory, *sample_csv_paths)
    users = [_user(client, f"user{i}") for i in range(11)]
    code = _create(client, users[0], team=FRANCHISES[0]).json()["code"]

    taken = client.post(f"/api/rooms/{code}/join", headers=users[1], json={"team_name": "csk"})
    assert taken.status_code == 409

    bogus = client.post(f"/api/rooms/{code}/join", headers=users[1], json={"team_name": "Titans"})
    assert bogus.status_code == 400

    for i in range(1, 10):
        res = client.post(f"/api/rooms/{code}/join", headers=users[i], json={"team_name": FRANCHISES[i]})
        assert res.status_code == 200, res.text

    again = client.post(f"/api/rooms/{code}/join", headers=users[1], json={"team_name": "MI"})
    # Already in the room: rejoining returns the room with their own franchise.
    assert again.status_code == 200
    mine = [p for p in again.json()["participants"] if p["team_name"] == FRANCHISES[1]]
    assert len(mine) == 1

    full = client.post(f"/api/rooms/{code}/join", headers=users[10], json={"team_name": "MI"})
    assert full.status_code == 409


@pytest.mark.asyncio
async def test_host_cannot_start_alone(client, db_session_factory, sample_csv_paths):
    await seed_sample_catalog(db_session_factory, *sample_csv_paths)
    host = _user(client, "host")
    code = _create(client, host).json()["code"]
    token = host["Authorization"].split()[1]
    with client.websocket_connect(f"/ws/rooms/{code}?token={token}") as ws:
        assert ws.receive_json()["type"] == "ROOM_SNAPSHOT"
        ws.send_json({"type": "START_AUCTION"})
        for _ in range(5):
            msg = ws.receive_json()
            if msg["type"] == "ERROR":
                assert "At least 2 teams" in msg["detail"]
                break
        else:
            raise AssertionError("expected an ERROR")


@pytest.mark.asyncio
async def test_only_host_edits_rules_and_only_before_start(
    client, db_session_factory, sample_csv_paths
):
    await seed_sample_catalog(db_session_factory, *sample_csv_paths)
    host = _user(client, "host")
    guest = _user(client, "guest")
    code = _create(client, host).json()["code"]
    client.post(f"/api/rooms/{code}/join", headers=guest, json={"team_name": "MI"})

    new_rules = {**GOOD_RULES, "starting_purse": 15000, "min_squad_size": 14, "default_bid_timer": 30}

    res = client.patch(f"/api/rooms/{code}/rules", headers=guest, json=new_rules)
    assert res.status_code == 403

    res = client.patch(f"/api/rooms/{code}/rules", headers=host, json={**new_rules, "min_squad_size": 5})
    assert res.status_code == 400

    res = client.patch(f"/api/rooms/{code}/rules", headers=host, json=new_rules)
    assert res.status_code == 200, res.text
    state = res.json()
    assert state["starting_purse"] == 15000
    assert state["min_squad_size"] == 14
    assert state["default_bid_timer"] == 30
    assert all(p["remaining_purse"] == 15000 for p in state["participants"])

    # A fresh load from the database sees the same rules
    client.app.state.auction_manager._rooms.clear()
    reloaded = client.get(f"/api/rooms/{code}/state", headers=guest).json()
    assert reloaded["starting_purse"] == 15000
    assert all(p["remaining_purse"] == 15000 for p in reloaded["participants"])

    token = host["Authorization"].split()[1]
    with client.websocket_connect(f"/ws/rooms/{code}?token={token}") as ws:
        ws.receive_json()
        ws.send_json({"type": "START_AUCTION"})
        for _ in range(10):
            if ws.receive_json()["type"] == "NEW_PLAYER":
                break
    res = client.patch(f"/api/rooms/{code}/rules", headers=host, json=GOOD_RULES)
    assert res.status_code == 409
