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


@pytest.mark.asyncio
async def test_offline_team_stops_holding_up_a_lot(client, db_session_factory, sample_csv_paths):
    await seed_sample_catalog(db_session_factory, *sample_csv_paths)
    tokens = [_register(client, f"away_u{i}", f"away{i}@example.com") for i in range(3)]
    me = [client.get("/api/auth/me", headers={"Authorization": f"Bearer {t}"}).json()["id"] for t in tokens]
    code = client.post(
        "/api/rooms",
        headers={"Authorization": f"Bearer {tokens[0]}"},
        json={
            "team_name": "CSK",
            "starting_purse": 12000,
            "min_squad_size": 11,
            "max_squad_size": 18,
            "max_overseas": 4,
            "default_bid_timer": 30,
        },
    ).json()["code"]
    for t, team in zip(tokens[1:], ["MI", "RCB"]):
        assert client.post(
            f"/api/rooms/{code}/join", headers={"Authorization": f"Bearer {t}"}, json={"team_name": team}
        ).status_code == 200

    manager = client.app.state.auction_manager
    state = await manager.get_or_load_room(code)
    await manager.start_auction(state, me[0])
    first = state.current_player.room_player_id

    # CSK and MI are online; RCB is offline.
    state.connections = {me[0]: [object()], me[1]: [object()]}
    await manager.place_bid(state, me[0], state.current_player.effective_base_price)
    await manager.pass_player(state, me[1])
    # RCB has not passed and is not yet counted as away: the lot is still open.
    assert state.current_player.room_player_id == first

    await manager._handle_offline_grace(state, me[2])
    assert state.current_player is None or state.current_player.room_player_id != first
    csk = state.participants[state.participants_by_user[me[0]]]
    assert csk.players_bought_count == 1

    # Back online: RCB can bid again.
    state.connections[me[2]] = []
    state.away_participant_ids.discard(state.participants_by_user[me[2]])
    assert state.participants_by_user[me[2]] not in state.skipped_participant_ids()
    manager.shutdown()


@pytest.mark.asyncio
async def test_left_team_can_rejoin_a_running_auction(client, db_session_factory, sample_csv_paths):
    await seed_sample_catalog(db_session_factory, *sample_csv_paths)
    host = _register(client, "rejoin_host", "rh@example.com")
    guest = _register(client, "rejoin_guest", "rg@example.com")
    outsider = _register(client, "rejoin_out", "ro@example.com")
    code = client.post(
        "/api/rooms",
        headers={"Authorization": f"Bearer {host}"},
        json={"team_name": "CSK", "starting_purse": 12000, "min_squad_size": 11,
              "max_squad_size": 18, "max_overseas": 4, "default_bid_timer": 30},
    ).json()["code"]
    client.post(f"/api/rooms/{code}/join", headers={"Authorization": f"Bearer {guest}"}, json={"team_name": "MI"})
    manager = client.app.state.auction_manager
    state = await manager.get_or_load_room(code)
    host_id = client.get("/api/auth/me", headers={"Authorization": f"Bearer {host}"}).json()["id"]
    await manager.start_auction(state, host_id)

    back = client.post(f"/api/rooms/{code}/join", headers={"Authorization": f"Bearer {guest}"}, json={"team_name": "RR"})
    assert back.status_code == 200, back.text
    teams = sorted(p["team_name"] for p in back.json()["participants"])
    assert teams == ["CSK", "MI"]  # kept their own franchise, no new team added

    late = client.post(f"/api/rooms/{code}/join", headers={"Authorization": f"Bearer {outsider}"}, json={"team_name": "RR"})
    assert late.status_code == 400
    manager.shutdown()


class _FakeWS:
    def __init__(self):
        self.sent = []

    async def send_json(self, msg):
        self.sent.append(msg)


@pytest.mark.asyncio
async def test_bidding_pauses_when_only_one_team_is_online(client, db_session_factory, sample_csv_paths):
    await seed_sample_catalog(db_session_factory, *sample_csv_paths)
    tokens = [_register(client, f"solo_u{i}", f"solo{i}@example.com") for i in range(2)]
    me = [client.get("/api/auth/me", headers={"Authorization": f"Bearer {t}"}).json()["id"] for t in tokens]
    code = client.post(
        "/api/rooms",
        headers={"Authorization": f"Bearer {tokens[0]}"},
        json={"team_name": "CSK", "starting_purse": 12000, "min_squad_size": 11,
              "max_squad_size": 18, "max_overseas": 4, "default_bid_timer": 30},
    ).json()["code"]
    client.post(f"/api/rooms/{code}/join", headers={"Authorization": f"Bearer {tokens[1]}"}, json={"team_name": "MI"})

    manager = client.app.state.auction_manager
    state = await manager.get_or_load_room(code)
    host_ws, guest_ws = _FakeWS(), _FakeWS()
    await manager.connect(code, me[0], host_ws)
    await manager.connect(code, me[1], guest_ws)
    await manager.start_auction(state, me[0])
    lot = state.current_player.room_player_id

    # MI drops; after the grace, only CSK is online, so bidding stops.
    await manager.disconnect(code, me[1], guest_ws)
    await manager._handle_offline_grace(state, me[1])
    assert state.status == "PAUSED" and state.auto_paused
    assert state.current_player.room_player_id == lot  # the lot is kept, not sold
    paused = [m for m in host_ws.sent if m.get("type") == "AUCTION_PAUSED"]
    assert paused and "Only one team" in paused[-1]["reason"]

    # The host can't force a resume alone.
    await manager.toggle_pause_resume(state, me[0], host_ws)
    assert state.status == "PAUSED"

    # MI comes back: bidding resumes on its own, same lot.
    await manager.connect(code, me[1], _FakeWS())
    assert state.status == "IN_PROGRESS" and not state.auto_paused
    assert state.current_player.room_player_id == lot
    manager.shutdown()


@pytest.mark.asyncio
async def test_auction_ends_once_no_team_can_buy_anyone(client, db_session_factory, sample_csv_paths):
    from dataclasses import replace

    await seed_sample_catalog(db_session_factory, *sample_csv_paths)
    tokens = [_register(client, f"full_x{i}", f"fx{i}@example.com") for i in range(2)]
    me = [client.get("/api/auth/me", headers={"Authorization": f"Bearer {t}"}).json()["id"] for t in tokens]
    code = client.post(
        "/api/rooms",
        headers={"Authorization": f"Bearer {tokens[0]}"},
        json={"team_name": "GT", "starting_purse": 12000, "min_squad_size": 11,
              "max_squad_size": 18, "max_overseas": 4, "default_bid_timer": 30},
    ).json()["code"]
    client.post(f"/api/rooms/{code}/join", headers={"Authorization": f"Bearer {tokens[1]}"}, json={"team_name": "RCB"})
    manager = client.app.state.auction_manager
    state = await manager.get_or_load_room(code)
    ws = [_FakeWS(), _FakeWS()]
    await manager.connect(code, me[0], ws[0])
    await manager.connect(code, me[1], ws[1])
    await manager.start_auction(state, me[0])

    # GT's squad is full and RCB has one slot left.
    state.rules = replace(state.rules, max_squad_size=1, min_squad_size=1)
    state.participants[state.participants_by_user[me[0]]].players_bought_count = 1
    await manager.place_bid(state, me[1], state.current_player.effective_base_price)

    assert state.status == "COMPLETED"
    types = [m["type"] for m in ws[1].sent]
    assert "PLAYER_SOLD" in types and types[-1] == "AUCTION_COMPLETED"
    # No flood of NEW_PLAYER/UNSOLD events for the players nobody can buy.
    assert "PLAYER_UNSOLD" not in types[types.index("PLAYER_SOLD"):]
    assert ws[1].sent[-1]["unsold_remaining"] > 0
    players = client.get(f"/api/rooms/{code}/players", headers={"Authorization": f"Bearer {tokens[0]}"}).json()
    assert all(p["status"] != "PENDING" for p in players)
    manager.shutdown()


@pytest.mark.asyncio
async def test_result_goes_out_first_and_next_player_follows_after_a_pause(
    client, db_session_factory, sample_csv_paths
):
    import asyncio

    await seed_sample_catalog(db_session_factory, *sample_csv_paths)
    tokens = [_register(client, f"gap_u{i}", f"gap{i}@example.com") for i in range(2)]
    me = [client.get("/api/auth/me", headers={"Authorization": f"Bearer {t}"}).json()["id"] for t in tokens]
    code = client.post(
        "/api/rooms",
        headers={"Authorization": f"Bearer {tokens[0]}"},
        json={"team_name": "CSK", "starting_purse": 12000, "min_squad_size": 11,
              "max_squad_size": 18, "max_overseas": 4, "default_bid_timer": 30},
    ).json()["code"]
    client.post(f"/api/rooms/{code}/join", headers={"Authorization": f"Bearer {tokens[1]}"}, json={"team_name": "MI"})
    manager = client.app.state.auction_manager
    manager.result_pause_seconds = 0.2
    state = await manager.get_or_load_room(code)
    ws = [_FakeWS(), _FakeWS()]
    await manager.connect(code, me[0], ws[0])
    await manager.connect(code, me[1], ws[1])
    await manager.start_auction(state, me[0])
    first = state.current_player.room_player_id

    await manager.place_bid(state, me[0], state.current_player.effective_base_price)
    await manager.pass_player(state, me[1])
    # SOLD is out at once; nobody is on the block during the pause.
    assert ws[1].sent[-1]["type"] == "PLAYER_SOLD"
    assert state.current_player is None
    # A late click meant for the sold player can't land on the next one.
    await manager.pass_player(state, me[1], ws[1])
    assert ws[1].sent[-1]["type"] == "ERROR"

    await asyncio.sleep(0.35)
    assert state.current_player is not None and state.current_player.room_player_id != first
    assert state.passed_participant_ids == set()
    manager.shutdown()
