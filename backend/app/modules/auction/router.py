from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect, status

from app.core.security import decode_access_token
from app.modules.auction.manager import AuctionManager
from app.modules.auth.service import get_user_by_id

router = APIRouter(tags=["auction"])


def get_auction_manager(websocket: WebSocket) -> AuctionManager:
    return websocket.app.state.auction_manager


@router.websocket("/ws/rooms/{code}")
async def auction_websocket(
    websocket: WebSocket,
    code: str,
    token: str | None = Query(default=None),
) -> None:
    if not token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Missing token")
        return

    payload = decode_access_token(token)
    if payload is None or "sub" not in payload:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid token")
        return

    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid token subject")
        return

    manager = get_auction_manager(websocket)
    async with manager.session_factory() as session:
        user = await get_user_by_id(session, user_id)
    if user is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="User not found")
        return

    await websocket.accept()
    state = await manager.connect(code, user.id, websocket)
    if state is None:
        await websocket.send_json(
            {"type": "ERROR", "detail": "Room not found or user is not a participant"}
        )
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Forbidden")
        return

    try:
        while True:
            data = await websocket.receive_json()
            if not isinstance(data, dict):
                await websocket.send_json({"type": "ERROR", "detail": "Invalid JSON object payload"})
                continue
            await manager.handle_client_event(code, user.id, data, websocket)
    except WebSocketDisconnect:
        await manager.disconnect(code, user.id, websocket)
    except Exception:
        await manager.disconnect(code, user.id, websocket)
