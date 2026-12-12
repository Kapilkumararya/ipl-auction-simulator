from pathlib import Path

import pytest
from sqlalchemy import select, update

from app.modules.matchsim.scoring import phase_for, slot_rating, team_overall
from app.modules.rooms.models import Room, RoomParticipant, RoomPlayer
from tests.conftest import seed_sample_catalog

HEADER = (
    "name,role,overseas,bat_ovr,bat_pp,bat_mid,bat_death,bowl_ovr,bowl_pp,bowl_mid,bowl_death,"
    "ovr,player_id,country,game_set_no,game_set,game_order,base_price,batting_position\n"
)


def _write_catalog(tmp_path: Path) -> tuple[Path, Path]:
    sets_csv = tmp_path / "sets.csv"
    sets_csv.write_text("name,code,set_order,base_price\nSet A,SA,1,20\n", encoding="utf-8")
    rows = []
    # 14 players for team one: 6 batters (bat_pp=90, bat_mid=70, bat_death=50), 8 bowlers ovr 80
    for i in range(6):
        rows.append(f"Bat {i},BA,F,80,90,70,50,20,20,20,20,80,P{i},India,1,SA,{i + 1},20L,opener")
    for i in range(8):
        rows.append(f"Bowl {i},B,F,30,30,30,30,80,80,80,80,80,Q{i},India,1,SA,{i + 7},20L,")
    # 5 players for team two (under 11): AR ovr 60
    for i in range(5):
        rows.append(f"All {i},AR,F,60,60,60,60,60,60,60,60,60,R{i},India,1,SA,{i + 20},20L,")
    players_csv = tmp_path / "players.csv"
    players_csv.write_text(HEADER + "\n".join(rows) + "\n", encoding="utf-8")
    return sets_csv, players_csv


def _register(client, username):
    res = client.post(
        "/api/auth/register",
        json={"username": username, "email": f"{username}@example.com", "password": "secret123"},
    )
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_scoring_rules():
    stats = {"bat_pp": 90, "bat_mid": 70, "bat_death": 50}
    assert [phase_for("BAT", p) for p in (1, 3, 4, 5, 6, 11)] == ["PP", "PP", "MID", "MID", "DEATH", "DEATH"]
    assert phase_for("WK", 2) == "PP" and phase_for("AR", 1) == "OVR" and phase_for("BOWL", 7) == "OVR"
    assert slot_rating("BAT", 2, 80, stats) == 90
    assert slot_rating("WK", 5, 80, stats) == 70
    assert slot_rating("BAT", 8, 80, stats) == 50
    assert slot_rating("AR", 1, 77, stats) == 77
    assert team_overall([100] * 10) == pytest.approx(90.91)


@pytest.mark.asyncio
async def test_match_sim_flow(client, db_session_factory, tmp_path):
    await seed_sample_catalog(db_session_factory, *_write_catalog(tmp_path))
    host = _register(client, "sim_host")
    guest = _register(client, "sim_guest")
    room = client.post(
        "/api/rooms",
        headers=host,
        json={"team_name": "CSK", "starting_purse": 12000, "min_squad_size": 11,
              "max_squad_size": 18, "max_overseas": 4, "default_bid_timer": 12},
    ).json()
    code = room["code"]
    assert client.post(f"/api/rooms/{code}/join", headers=guest, json={"team_name": "MI"}).status_code == 200

    # Not started yet, and only allowed once the auction is complete.
    assert client.get(f"/api/rooms/{code}/match-sim", headers=host).json()["status"] == "NOT_STARTED"
    assert client.post(f"/api/rooms/{code}/match-sim/start", headers=host).status_code == 409

    # Fake a finished auction: Bat/Bowl to CSK, All to MI.
    async with db_session_factory() as s:
        r = (await s.execute(select(Room).where(Room.code == code))).scalar_one()
        parts = {p.team_name: p.id for p in (await s.execute(
            select(RoomParticipant).where(RoomParticipant.room_id == r.id))).scalars()}
        rps = (await s.execute(select(RoomPlayer).where(RoomPlayer.room_id == r.id))).scalars().all()
        from app.modules.players.models import Player
        names = dict((await s.execute(select(Player.id, Player.name))).all())
        for rp in rps:
            owner = "MI" if names[rp.player_id].startswith("All") else "CSK"
            rp.status, rp.sold_to_participant_id, rp.sold_price = "SOLD", parts[owner], 20
        await s.execute(update(Room).where(Room.id == r.id).values(status="COMPLETED"))
        await s.commit()

    assert client.post(f"/api/rooms/{code}/match-sim/start", headers=guest).status_code == 403
    st = client.post(f"/api/rooms/{code}/match-sim/start", headers=host).json()
    assert st["status"] == "PICKING" and st["my_required"] == 11 and len(st["my_squad"]) == 14

    rating_keys = {"ovr", "bat_pp", "bat_mid", "bat_death", "bowl_ovr", "rating", "sim_stats"}
    assert all(rating_keys.isdisjoint(p) for p in st["my_squad"])
    squad = {p["name"]: p["room_player_id"] for p in st["my_squad"]}
    bad = client.put(f"/api/rooms/{code}/match-sim/lineup", headers=host, json={"room_player_ids": [squad["Bat 0"]] * 11})
    assert bad.status_code == 422
    guest_state = client.get(f"/api/rooms/{code}/match-sim", headers=guest).json()
    guest_ids = [p["room_player_id"] for p in guest_state["my_squad"]]
    assert guest_state["my_required"] == 5
    stolen = client.put(f"/api/rooms/{code}/match-sim/lineup", headers=guest,
                        json={"room_player_ids": guest_ids[:4] + [squad["Bat 0"]]})
    assert stolen.status_code == 422

    # Batters at 1-5 (3 x pp 90 + 2 x mid 70), Bat 5 at 6 (death 50), 5 bowlers (80).
    order = [squad[f"Bat {i}"] for i in range(6)] + [squad[f"Bowl {i}"] for i in range(5)]
    res = client.put(f"/api/rooms/{code}/match-sim/lineup", headers=host, json={"room_player_ids": order})
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "PICKING" and res.json()["results"] is None

    res = client.put(f"/api/rooms/{code}/match-sim/lineup", headers=guest, json={"room_player_ids": guest_ids})
    final = res.json()
    assert final["status"] == "DONE"
    top, second = final["results"]
    assert top["team_name"] == "CSK" and top["rank"] == 1
    assert top["score"] == pytest.approx(round((3 * 90 + 2 * 70 + 50 + 5 * 80) / 11, 2))
    assert all("rating" not in s for r in final["results"] for s in r["lineup"])
    assert [s["phase"] for s in top["lineup"][:6]] == ["PP", "PP", "PP", "MID", "MID", "DEATH"]
    assert second["score"] == pytest.approx(round(5 * 60 / 11, 2))
    assert second["lineup"][5]["room_player_id"] is None
    assert final["winner_team_names"] == ["CSK"]

    # Locked after results.
    assert client.put(f"/api/rooms/{code}/match-sim/lineup", headers=host, json={"room_player_ids": order}).status_code == 409
