from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.auction.manager import AuctionManager
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.rooms.schemas import CreateRoomRequest, JoinRoomRequest, RoomStateResponse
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
