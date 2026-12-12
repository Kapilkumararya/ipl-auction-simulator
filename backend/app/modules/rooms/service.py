import secrets
import string

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.auth.models import User
from app.modules.players.models import Player
from app.modules.rooms.models import Room, RoomParticipant, RoomPlayer
from app.core.config import settings
from app.modules.rooms.rules import check_room_rules, normalise_franchise
from app.modules.rooms.schemas import CreateRoomRequest, JoinRoomRequest

ROOM_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


async def _generate_unique_room_code(session: AsyncSession) -> str:
    for _ in range(20):
        code = "".join(secrets.choice(ROOM_CODE_ALPHABET) for _ in range(6))
        existing = await session.execute(select(Room.id).where(Room.code == code))
        if existing.scalar_one_or_none() is None:
            return code
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Could not generate unique room code",
    )


async def create_room(
    session: AsyncSession,
    host_user: User,
    data: CreateRoomRequest,
) -> Room:
    """Create a new auction room, enroll the host, and snapshot all catalog players."""
    host_team = normalise_franchise(data.team_name)

    catalog_res = await session.execute(
        select(Player).options(selectinload(Player.auction_set))
    )
    catalog_players = catalog_res.scalars().all()
    if not catalog_players:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Player catalog is empty. Import sets.csv and players.csv first.",
        )

    effective_prices = [
        p.base_price_override if p.base_price_override is not None else p.auction_set.base_price
        for p in catalog_players
    ]
    lowest_base = min(effective_prices)
    check_room_rules(
        starting_purse=data.starting_purse,
        min_squad_size=data.min_squad_size,
        max_squad_size=data.max_squad_size,
        max_overseas=data.max_overseas,
        default_bid_timer=data.default_bid_timer,
        lowest_base_price=lowest_base,
    )

    code = await _generate_unique_room_code(session)
    room = Room(
        code=code,
        host_user_id=host_user.id,
        status="LOBBY",
        starting_purse=data.starting_purse,
        min_squad_size=data.min_squad_size,
        max_squad_size=data.max_squad_size,
        max_overseas=data.max_overseas,
        default_bid_timer=data.default_bid_timer,
        current_set_order=None,
    )
    session.add(room)
    await session.flush()

    host_participant = RoomParticipant(
        room_id=room.id,
        user_id=host_user.id,
        team_name=host_team,
        remaining_purse=data.starting_purse,
        players_bought_count=0,
        overseas_bought_count=0,
    )
    session.add(host_participant)

    for player in catalog_players:
        eff_price = (
            player.base_price_override
            if player.base_price_override is not None
            else player.auction_set.base_price
        )
        session.add(
            RoomPlayer(
                room_id=room.id,
                player_id=player.id,
                set_order=player.auction_set.set_order,
                set_name=player.auction_set.name,
                effective_base_price=eff_price,
                status="PENDING",
            )
        )

    await session.commit()
    await session.refresh(room)
    return room


async def join_room(
    session: AsyncSession,
    code: str,
    user: User,
    data: JoinRoomRequest,
) -> tuple[Room, RoomParticipant]:
    """Join an existing LOBBY room with a franchise nobody in the room has picked yet,
    or rejoin a room you are already in (any state) with your own franchise."""
    normalized = code.strip().upper()
    res = await session.execute(select(Room).where(Room.code == normalized))
    room = res.scalar_one_or_none()
    if room is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found")

    existing_user_res = await session.execute(
        select(RoomParticipant).where(
            RoomParticipant.room_id == room.id,
            RoomParticipant.user_id == user.id,
        )
    )
    existing = existing_user_res.scalar_one_or_none()
    if existing is not None:
        # Rejoin: a team that left (or lost its tab) gets its own franchise back,
        # in any room state. The team picked on the form is ignored.
        return room, existing

    if room.status != "LOBBY":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot join room in '{room.status}' state",
        )

    team_code = normalise_franchise(data.team_name)

    existing_team_res = await session.execute(
        select(RoomParticipant).where(
            RoomParticipant.room_id == room.id,
            func.lower(RoomParticipant.team_name) == team_code.lower(),
        )
    )
    if existing_team_res.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Team name '{team_code}' is already taken in this room",
        )

    count_res = await session.execute(
        select(func.count(RoomParticipant.id)).where(RoomParticipant.room_id == room.id)
    )
    if int(count_res.scalar_one()) >= settings.MAX_TEAMS_PER_ROOM:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"This room is full ({settings.MAX_TEAMS_PER_ROOM} teams).",
        )

    participant = RoomParticipant(
        room_id=room.id,
        user_id=user.id,
        team_name=team_code,
        remaining_purse=room.starting_purse,
        players_bought_count=0,
        overseas_bought_count=0,
    )
    session.add(participant)
    await session.commit()
    await session.refresh(participant)
    return room, participant
