import pytest
from sqlalchemy import select

from app.modules.players.models import Player
from tests.conftest import seed_sample_catalog


def _register(client, username: str, email: str, password: str = "secret123"):
    res = client.post(
        "/api/auth/register",
        json={"username": username, "email": email, "password": password},
    )
    assert res.status_code == 201, res.text
    return res.json()


@pytest.mark.asyncio
async def test_auth_and_room_lifecycle_with_catalog_isolation(
    client, db_session_factory, sample_csv_paths
):
    sets_path, players_path = sample_csv_paths
    await seed_sample_catalog(db_session_factory, sets_path, players_path)

    u1 = _register(client, "host_user", "host@example.com")
    u2 = _register(client, "guest_user", "guest@example.com")

    # Login via email works
    login_res = client.post(
        "/api/auth/login",
        json={"username_or_email": "host@example.com", "password": "secret123"},
    )
    assert login_res.status_code == 200
    assert login_res.json()["user"]["username"] == "host_user"

    # /me check
    me_res = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {u1['access_token']}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["username"] == "host_user"

    # Create room
    create_res = client.post(
        "/api/rooms",
        headers={"Authorization": f"Bearer {u1['access_token']}"},
        json={
            "team_name": "Mumbai Indians",
            "starting_purse": 5000,
            "min_squad_size": 2,
            "max_squad_size": 5,
            "max_overseas": 2,
            "default_bid_timer": 10,
        },
    )
    assert create_res.status_code == 201, create_res.text
    room = create_res.json()
    code = room["code"]
    assert len(code) == 6
    assert room["status"] == "LOBBY"
    assert room["total_pending_players"] == 4
    assert room["lowest_set_base_price"] == 20

    # Duplicate team name rejected
    dup_join = client.post(
        f"/api/rooms/{code}/join",
        headers={"Authorization": f"Bearer {u2['access_token']}"},
        json={"team_name": "mumbai indians"},
    )
    assert dup_join.status_code == 409

    # Join with unique team name
    join_res = client.post(
        f"/api/rooms/{code}/join",
        headers={"Authorization": f"Bearer {u2['access_token']}"},
        json={"team_name": "Chennai Super Kings"},
    )
    assert join_res.status_code == 200, join_res.text
    joined_state = join_res.json()
    assert len(joined_state["participants"]) == 2

    # Mutating master catalog after room creation must not affect room snapshot
    async with db_session_factory() as session:
        virat = (
            await session.execute(select(Player).where(Player.name == "Virat Kohli"))
        ).scalar_one()
        virat.base_price_override = 999
        await session.commit()

    state_res = client.get(
        f"/api/rooms/{code}/state",
        headers={"Authorization": f"Bearer {u2['access_token']}"},
    )
    assert state_res.status_code == 200
    assert state_res.json()["lowest_set_base_price"] == 20
