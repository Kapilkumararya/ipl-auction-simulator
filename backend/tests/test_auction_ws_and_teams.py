import asyncio
import time

import pytest

from tests.conftest import seed_sample_catalog


def _register_and_login(client, username: str, email: str):
    res = client.post(
        "/api/auth/register",
        json={"username": username, "email": email, "password": "password123"},
    )
    assert res.status_code == 201
    return res.json()


def _recv_until(ws, target_types: set[str], max_msgs: int = 40):
    seen = []
    for _ in range(max_msgs):
        msg = ws.receive_json()
        seen.append(msg)
        if msg.get("type") in target_types:
            return msg, seen
    raise AssertionError(f"Did not receive {target_types}; saw {[m.get('type') for m in seen]}")


@pytest.mark.asyncio
async def test_concurrent_bids_race_condition_guarded_by_lock(
    client, db_session_factory, sample_csv_paths
):
    sets_path, players_path = sample_csv_paths
    await seed_sample_catalog(db_session_factory, sets_path, players_path)

    u1 = _register_and_login(client, "race_u1", "race1@example.com")
    u2 = _register_and_login(client, "race_u2", "race2@example.com")

    room = client.post(
        "/api/rooms",
        headers={"Authorization": f"Bearer {u1['access_token']}"},
        json={
            "team_name": "Titans",
            "starting_purse": 5000,
            "min_squad_size": 1,
            "max_squad_size": 5,
            "max_overseas": 2,
            "default_bid_timer": 10,
        },
    ).json()
    code = room["code"]
    client.post(
        f"/api/rooms/{code}/join",
        headers={"Authorization": f"Bearer {u2['access_token']}"},
        json={"team_name": "Royals"},
    )

    manager = client.app.state.auction_manager
    state = await manager.get_or_load_room(code)
    await manager.start_auction(state, u1["user"]["id"])

    required = state.current_player.effective_base_price
    # Fire two simultaneous bids for the exact same opening amount
    await asyncio.gather(
        manager.place_bid(state, u1["user"]["id"], required),
        manager.place_bid(state, u2["user"]["id"], required),
    )

    assert state.current_bid == required
    assert len(state.bid_history) == 1
    manager.shutdown()


@pytest.mark.asyncio
async def test_full_2_set_auction_completion_and_saved_teams(
    client, db_session_factory, sample_csv_paths
):
    sets_path, players_path = sample_csv_paths
    await seed_sample_catalog(db_session_factory, sets_path, players_path)

    u1 = _register_and_login(client, "full_u1", "full1@example.com")
    u2 = _register_and_login(client, "full_u2", "full2@example.com")

    room = client.post(
        "/api/rooms",
        headers={"Authorization": f"Bearer {u1['access_token']}"},
        json={
            "team_name": "Knight Riders",
            "starting_purse": 2000,
            "min_squad_size": 1,
            "max_squad_size": 4,
            "max_overseas": 2,
            "default_bid_timer": 10,
        },
    ).json()
    code = room["code"]
    client.post(
        f"/api/rooms/{code}/join",
        headers={"Authorization": f"Bearer {u2['access_token']}"},
        json={"team_name": "Sunrisers"},
    )

    with (
        client.websocket_connect(f"/ws/rooms/{code}?token={u1['access_token']}") as ws1,
        client.websocket_connect(f"/ws/rooms/{code}?token={u2['access_token']}") as ws2,
    ):
        # Initial snapshots
        snap1, _ = _recv_until(ws1, {"ROOM_SNAPSHOT"})
        assert snap1["data"]["status"] == "LOBBY"
        _recv_until(ws2, {"ROOM_SNAPSHOT"})

        # Host starts auction
        ws1.send_json({"type": "START_AUCTION"})
        _recv_until(ws1, {"NEW_PLAYER"})
        _recv_until(ws2, {"NEW_PLAYER"})

        # Drive all 4 players (2 in Marquee Set 1, 2 in Uncapped Set 1) to completion via fast-forward
        sold_count = 0
        unsold_count = 0
        completed = False

        for step in range(4):
            snap = client.get(
                f"/api/rooms/{code}/state",
                headers={"Authorization": f"Bearer {u1['access_token']}"},
            ).json()
            assert snap["current_player"] is not None
            req = snap["required_next_bid"]

            if step == 0:
                # U1 bids, U2 passes -> immediate SOLD to U1
                ws1.send_json({"type": "PLACE_BID", "expected_amount": req})
                _recv_until(ws1, {"BID_ACCEPTED"})
                _recv_until(ws2, {"BID_ACCEPTED"})

                ws2.send_json({"type": "PASS_PLAYER"})
                ev1, _ = _recv_until(ws1, {"PLAYER_SOLD"})
                assert ev1["sold_price"] == req
                sold_count += 1
            elif step == 1:
                # U2 bids, U1 bids higher, U2 passes -> immediate SOLD to U1
                ws2.send_json({"type": "PLACE_BID", "expected_amount": req})
                bid_ev, _ = _recv_until(ws1, {"BID_ACCEPTED"})
                _recv_until(ws2, {"BID_ACCEPTED"})

                ws1.send_json({"type": "PLACE_BID", "expected_amount": bid_ev["required_next_bid"]})
                _recv_until(ws1, {"BID_ACCEPTED"})
                _recv_until(ws2, {"BID_ACCEPTED"})

                ws2.send_json({"type": "PASS_PLAYER"})
                _recv_until(ws1, {"PLAYER_SOLD"})
                sold_count += 1
            elif step == 2:
                # U2 bids, U1 passes -> SOLD to U2 (Set 2!)
                assert snap["current_set_order"] == 2
                ws2.send_json({"type": "PLACE_BID", "expected_amount": req})
                _recv_until(ws1, {"BID_ACCEPTED"})
                _recv_until(ws2, {"BID_ACCEPTED"})
                ws1.send_json({"type": "PASS_PLAYER"})
                _recv_until(ws2, {"PLAYER_SOLD"})
                sold_count += 1
            else:
                # Both pass -> UNSOLD + AUCTION_COMPLETED
                ws1.send_json({"type": "PASS_PLAYER"})
                _recv_until(ws2, {"PLAYER_PASSED"})
                ws2.send_json({"type": "PASS_PLAYER"})
                _recv_until(ws1, {"PLAYER_UNSOLD"})
                unsold_count += 1
                _recv_until(ws1, {"AUCTION_COMPLETED"})
                completed = True

            if not completed:
                _recv_until(ws1, {"NEW_PLAYER"})
                _recv_until(ws2, {"NEW_PLAYER"})

        assert completed
        assert sold_count == 3
        assert unsold_count == 1

    # Verify permanent team history endpoints
    u1_teams = client.get(
        "/api/users/me/teams",
        headers={"Authorization": f"Bearer {u1['access_token']}"},
    )
    assert u1_teams.status_code == 200
    assert u1_teams.json()["total"] == 1
    assert u1_teams.json()["items"][0]["player_count"] == 2

    u1_latest = client.get(
        "/api/users/me/teams/latest",
        headers={"Authorization": f"Bearer {u1['access_token']}"},
    )
    assert u1_latest.status_code == 200
    latest_data = u1_latest.json()
    assert latest_data["team_name"] == "Knight Riders"
    assert len(latest_data["players"]) == 2

    u2_latest = client.get(
        "/api/users/me/teams/latest",
        headers={"Authorization": f"Bearer {u2['access_token']}"},
    )
    assert u2_latest.status_code == 200
    assert len(u2_latest.json()["players"]) == 1

    detail_res = client.get(
        f"/api/teams/{latest_data['id']}",
        headers={"Authorization": f"Bearer {u2['access_token']}"},
    )
    assert detail_res.status_code == 200
    assert detail_res.json()["id"] == latest_data["id"]


@pytest.mark.asyncio
async def test_reconnect_snapshot_and_host_disconnect_failover(
    client, db_session_factory, sample_csv_paths
):
    sets_path, players_path = sample_csv_paths
    await seed_sample_catalog(db_session_factory, sets_path, players_path)

    u1 = _register_and_login(client, "host_drop", "hd1@example.com")
    u2 = _register_and_login(client, "backup_host", "hd2@example.com")

    room = client.post(
        "/api/rooms",
        headers={"Authorization": f"Bearer {u1['access_token']}"},
        json={
            "team_name": "Capitals",
            "starting_purse": 5000,
            "min_squad_size": 1,
            "max_squad_size": 5,
            "max_overseas": 2,
            "default_bid_timer": 20,
        },
    ).json()
    code = room["code"]
    client.post(
        f"/api/rooms/{code}/join",
        headers={"Authorization": f"Bearer {u2['access_token']}"},
        json={"team_name": "Giants"},
    )

    with client.websocket_connect(f"/ws/rooms/{code}?token={u2['access_token']}") as ws2:
        _recv_until(ws2, {"ROOM_SNAPSHOT"})

        with client.websocket_connect(f"/ws/rooms/{code}?token={u1['access_token']}") as ws1:
            _recv_until(ws1, {"ROOM_SNAPSHOT"})
            ws1.send_json({"type": "START_AUCTION"})
            new_ev, _ = _recv_until(ws1, {"NEW_PLAYER"})
            _recv_until(ws2, {"NEW_PLAYER"})

            # U2 places opening bid, then reconnect check via REST /state
            ws2.send_json({"type": "PLACE_BID", "expected_amount": new_ev["required_next_bid"]})
            _recv_until(ws2, {"BID_ACCEPTED"})

            snap = client.get(
                f"/api/rooms/{code}/state",
                headers={"Authorization": f"Bearer {u2['access_token']}"},
            ).json()
            assert snap["current_bid"] == new_ev["required_next_bid"]
            assert snap["highest_bidder_team_name"] == "Giants"

        # Host (ws1) disconnected mid-auction; wait past host_grace_seconds (0.15s in fixture)
        time.sleep(0.3)
        transfer_ev, _ = _recv_until(ws2, {"HOST_TRANSFERRED"})
        assert transfer_ev["host_user_id"] == u2["user"]["id"]
        pause_ev, _ = _recv_until(ws2, {"AUCTION_PAUSED"})
        assert "Host disconnected" in pause_ev["reason"]
