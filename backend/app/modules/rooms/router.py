from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.modules.auction.manager import AuctionManager
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.rooms.models import Room, RoomParticipant, RoomPlayer
from app.modules.rooms.rules import check_room_rules
from app.modules.rooms.schemas import (
    CreateRoomRequest,
    JoinRoomRequest,
    RoomPlayerOut,
    RoomStateResponse,
    UpdateRoomRulesRequest,
)
from app.modules.rooms.service import create_room, join_room

router = APIRouter(prefix="/api/rooms", tags=["rooms"])


def _get_manager(request: Request) -> AuctionManager:
    return request.app.state.auction_manager


@router.post("", response_model=RoomStateResponse, status_code=status.HTTP_201_CREATED)
async def create_auction_room(
    payload: CreateRoomRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RoomStateResponse:
    room = await create_room(db, current_user, payload)
    manager = _get_manager(request)
    snapshot = await manager.build_snapshot(room.code)
    if snapshot is None:
        raise HTTPException(status_code=500, detail="Failed to build room snapshot")
    return RoomStateResponse.model_validate(snapshot)


@router.post("/{code}/join", response_model=RoomStateResponse)
async def join_auction_room(
    code: str,
    payload: JoinRoomRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RoomStateResponse:
    room, participant = await join_room(db, code, current_user, payload)
    manager = _get_manager(request)
    await manager.sync_new_participant(room.code, participant, current_user.username)
    snapshot = await manager.build_snapshot(room.code)
    if snapshot is None:
        raise HTTPException(status_code=404, detail="Room not found")
    return RoomStateResponse.model_validate(snapshot)


@router.get("/{code}/state", response_model=RoomStateResponse)
async def get_room_state(
    code: str,
    request: Request,
    _current_user: User = Depends(get_current_user),
) -> RoomStateResponse:
    manager = _get_manager(request)
    snapshot = await manager.build_snapshot(code)
    if snapshot is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found")
    return RoomStateResponse.model_validate(snapshot)


@router.get("/{code}/players", response_model=list[RoomPlayerOut])
async def list_room_players(
    code: str,
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[RoomPlayerOut]:
    """Read-only: the room's whole player pool with each player's set and status."""
    room = (
        await db.execute(select(Room).where(Room.code == code.strip().upper()))
    ).scalar_one_or_none()
    if room is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found")
    teams = dict(
        (
            await db.execute(
                select(RoomParticipant.id, RoomParticipant.team_name).where(
                    RoomParticipant.room_id == room.id
                )
            )
        ).all()
    )
    rows = (
        await db.execute(
            select(RoomPlayer)
            .where(RoomPlayer.room_id == room.id)
            .options(selectinload(RoomPlayer.player))
            .order_by(RoomPlayer.set_order, RoomPlayer.effective_base_price.desc(), RoomPlayer.id)
        )
    ).scalars().all()
    return [
        RoomPlayerOut(
            room_player_id=rp.id,
            player_id=rp.player_id,
            name=rp.player.name,
            role=rp.player.role,
            country=rp.player.country,
            is_overseas=rp.player.is_overseas,
            set_order=rp.set_order,
            set_name=rp.set_name,
            effective_base_price=rp.effective_base_price,
            ovr=rp.player.ovr,
            status=rp.status,
            sold_price=rp.sold_price,
            sold_to_team_name=teams.get(rp.sold_to_participant_id),
        )
        for rp in rows
    ]


@router.patch("/{code}/rules", response_model=RoomStateResponse)
async def update_room_rules(
    code: str,
    payload: UpdateRoomRulesRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
) -> RoomStateResponse:
    """Host-only. Change the room rules before the auction starts; everyone gets the new snapshot."""
    manager = _get_manager(request)
    state = await manager.get_or_load_room(code)
    if state is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found")
    check_room_rules(
        starting_purse=payload.starting_purse,
        min_squad_size=payload.min_squad_size,
        max_squad_size=payload.max_squad_size,
        max_overseas=payload.max_overseas,
        default_bid_timer=payload.default_bid_timer,
        lowest_base_price=state.rules.lowest_set_base_price,
    )
    snapshot = await manager.update_rules(code, current_user.id, payload.model_dump())
    return RoomStateResponse.model_validate(snapshot)
