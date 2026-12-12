import asyncio
import random
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from typing import Any, Callable, Literal

from fastapi import HTTPException, WebSocket
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.modules.auction.engine import (
    AuctionRules,
    BidderSnapshot,
    BlockPlayerSnapshot,
    check_fast_forward_outcome,
    compute_max_allowed_bid,
    compute_required_next_bid,
    validate_bid,
    validate_pass,
)
from app.modules.auction.timer import CountdownTimer
from app.modules.rooms.models import Room, RoomParticipant, RoomPlayer
from app.modules.teams.service import save_completed_auction_teams


@dataclass
class BoughtPlayerRecord:
    room_player_id: int
    player_id: int
    name: str
    role: str
    country: str
    is_overseas: bool
    sold_price: int


@dataclass
class ParticipantRuntime:
    participant_id: int
    user_id: int
    username: str
    team_name: str
    remaining_purse: int
    players_bought_count: int
    overseas_bought_count: int
    bought_players: list[BoughtPlayerRecord] = field(default_factory=list)

    def to_bidder_snapshot(self) -> BidderSnapshot:
        return BidderSnapshot(
            participant_id=self.participant_id,
            team_name=self.team_name,
            remaining_purse=self.remaining_purse,
            players_bought_count=self.players_bought_count,
            overseas_bought_count=self.overseas_bought_count,
        )


@dataclass
class ActivePlayerRuntime:
    room_player_id: int
    player_id: int
    name: str
    role: str
    country: str
    is_overseas: bool
    set_order: int
    set_name: str
    effective_base_price: int
    ovr: int | None = None
    batting_position: str | None = None
    sim_stats: dict[str, Any] | None = None

    def to_block_snapshot(self) -> BlockPlayerSnapshot:
        return BlockPlayerSnapshot(
            room_player_id=self.room_player_id,
            player_id=self.player_id,
            name=self.name,
            is_overseas=self.is_overseas,
            effective_base_price=self.effective_base_price,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "room_player_id": self.room_player_id,
            "player_id": self.player_id,
            "name": self.name,
            "role": self.role,
            "country": self.country,
            "is_overseas": self.is_overseas,
            "set_order": self.set_order,
            "set_name": self.set_name,
            "effective_base_price": self.effective_base_price,
            "ovr": self.ovr,
            "batting_position": self.batting_position,
            "sim_stats": self.sim_stats,
        }


@dataclass
class RoomRuntimeState:
    room_id: int
    code: str
    host_user_id: int
    status: str
    rules: AuctionRules
    set_timers: dict[int, int]
    set_names: dict[int, str]
    participants: dict[int, ParticipantRuntime] = field(default_factory=dict)
    participants_by_user: dict[int, int] = field(default_factory=dict)
    current_set_order: int | None = None
    current_set_name: str | None = None
    current_set_timer_seconds: int = 20
    current_player: ActivePlayerRuntime | None = None
    current_bid: int | None = None
    highest_bidder_participant_id: int | None = None
    passed_participant_ids: set[int] = field(default_factory=set)
    bid_history: list[dict[str, Any]] = field(default_factory=list)
    timer_remaining: int = 0
    timer_duration: int = 20
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    timer: CountdownTimer = field(default_factory=CountdownTimer)
    connections: dict[int, list[WebSocket]] = field(default_factory=dict)
    connection_order: list[int] = field(default_factory=list)
    host_disconnect_task: asyncio.Task | None = None
    # Teams offline past the grace period; they don't hold up a lot.
    away_participant_ids: set[int] = field(default_factory=set)
    away_tasks: dict[int, asyncio.Task] = field(default_factory=dict)
    # Paused automatically because fewer than two teams were online.
    auto_paused: bool = False
    # Pending "put the next player up" after a SOLD/UNSOLD result is shown.
    next_lot_task: asyncio.Task | None = None

    def online_team_count(self) -> int:
        return sum(
            1
            for uid, sockets in self.connections.items()
            if sockets and uid in self.participants_by_user
        )

    def skipped_participant_ids(self) -> set[int]:
        """Teams that can't bid on this lot right now: passed or offline."""
        return self.passed_participant_ids | self.away_participant_ids


class AuctionManager:
    """In-memory single-worker coordinator for live multiplayer auctions."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        tick_interval_seconds: float = 1.0,
        host_grace_seconds: float | None = None,
        offline_grace_seconds: float | None = None,
        result_pause_seconds: float | None = None,
    ) -> None:
        self.session_factory = session_factory
        self.tick_interval_seconds = tick_interval_seconds
        self.host_grace_seconds = (
            host_grace_seconds
            if host_grace_seconds is not None
            else float(settings.HOST_DISCONNECT_GRACE_SECONDS)
        )
        self.result_pause_seconds = (
            result_pause_seconds
            if result_pause_seconds is not None
            else float(settings.RESULT_PAUSE_SECONDS)
        )
        self.offline_grace_seconds = (
            offline_grace_seconds
            if offline_grace_seconds is not None
            else float(settings.OFFLINE_GRACE_SECONDS)
        )
        self._rooms: dict[str, RoomRuntimeState] = {}
        self._load_lock = asyncio.Lock()

    def get_room_if_loaded(self, code: str) -> RoomRuntimeState | None:
        return self._rooms.get(code.upper())

    def shutdown(self) -> None:
        """Cancel all background timer and failover tasks on app shutdown."""
        for state in self._rooms.values():
            state.timer.cancel()
            if state.host_disconnect_task is not None and not state.host_disconnect_task.done():
                state.host_disconnect_task.cancel()
            if state.next_lot_task is not None and not state.next_lot_task.done():
                state.next_lot_task.cancel()

    async def get_or_load_room(self, code: str) -> RoomRuntimeState | None:
        normalized = code.upper()
        if normalized in self._rooms:
            return self._rooms[normalized]

        async with self._load_lock:
            if normalized in self._rooms:
                return self._rooms[normalized]

            async with self.session_factory() as session:
                res = await session.execute(
                    select(Room)
                    .where(Room.code == normalized)
                    .options(
                        selectinload(Room.participants).selectinload(RoomParticipant.user),
                        selectinload(Room.room_players).selectinload(RoomPlayer.player),
                    )
                )
                room = res.scalar_one_or_none()
                if room is None:
                    return None

                set_timers: dict[int, int] = {}
                set_names: dict[int, str] = {}
                base_prices: list[int] = []
                sold_by_participant: dict[int, list[BoughtPlayerRecord]] = {}

                for rp in room.room_players:
                    base_prices.append(rp.effective_base_price)
                    set_names[rp.set_order] = rp.set_name
                    # The host's room timer applies to every set. Catalog sets all
                    # carry a 30s default, which used to override the room setting.
                    set_timers.setdefault(rp.set_order, room.default_bid_timer)

                    if rp.status == "SOLD" and rp.sold_to_participant_id is not None and rp.player:
                        sold_by_participant.setdefault(rp.sold_to_participant_id, []).append(
                            BoughtPlayerRecord(
                                room_player_id=rp.id,
                                player_id=rp.player_id,
                                name=rp.player.name,
                                role=rp.player.role,
                                country=rp.player.country,
                                is_overseas=rp.player.is_overseas,
                                sold_price=rp.sold_price or rp.effective_base_price,
                            )
                        )

                lowest_base = min(base_prices) if base_prices else 20
                rules = AuctionRules(
                    starting_purse=room.starting_purse,
                    min_squad_size=room.min_squad_size,
                    max_squad_size=room.max_squad_size,
                    max_overseas=room.max_overseas,
                    default_bid_timer=room.default_bid_timer,
                    lowest_set_base_price=lowest_base,
                )

                # If server restarted mid-auction, recover safely into PAUSED state
                recovered_status = "PAUSED" if room.status == "IN_PROGRESS" else room.status
                if room.status == "IN_PROGRESS":
                    room.status = "PAUSED"
                    await session.commit()

                state = RoomRuntimeState(
                    room_id=room.id,
                    code=room.code,
                    host_user_id=room.host_user_id,
                    status=recovered_status,
                    rules=rules,
                    set_timers=set_timers,
                    set_names=set_names,
                    current_set_order=room.current_set_order,
                    current_set_name=(
                        set_names.get(room.current_set_order)
                        if room.current_set_order is not None
                        else None
                    ),
                    current_set_timer_seconds=(
                        set_timers.get(room.current_set_order, room.default_bid_timer)
                        if room.current_set_order is not None
                        else room.default_bid_timer
                    ),
                    timer=CountdownTimer(tick_interval_seconds=self.tick_interval_seconds),
                )

                for p in sorted(room.participants, key=lambda x: x.id):
                    pr = ParticipantRuntime(
                        participant_id=p.id,
                        user_id=p.user_id,
                        username=p.user.username if p.user else f"user-{p.user_id}",
                        team_name=p.team_name,
                        remaining_purse=p.remaining_purse,
                        players_bought_count=p.players_bought_count,
                        overseas_bought_count=p.overseas_bought_count,
                        bought_players=sold_by_participant.get(p.id, []),
                    )
                    state.participants[p.id] = pr
                    state.participants_by_user[p.user_id] = p.id

                self._rooms[normalized] = state
                return state

    async def sync_new_participant(self, code: str, participant: RoomParticipant, username: str) -> None:
        """Update in-memory room state when a participant joins via REST and broadcast snapshot."""
        state = self.get_room_if_loaded(code)
        if state is None:
            return
        async with state.lock:
            if participant.id not in state.participants:
                state.participants[participant.id] = ParticipantRuntime(
                    participant_id=participant.id,
                    user_id=participant.user_id,
                    username=username,
                    team_name=participant.team_name,
                    remaining_purse=participant.remaining_purse,
                    players_bought_count=participant.players_bought_count,
                    overseas_bought_count=participant.overseas_bought_count,
                )
                state.participants_by_user[participant.user_id] = participant.id
            snapshot = await self._build_snapshot_unlocked(state)
        await self._broadcast(state, {"type": "ROOM_SNAPSHOT", "data": snapshot})

    async def update_rules(self, code: str, user_id: int, new_rules: dict[str, int]) -> dict[str, Any]:
        """Host-only, LOBBY-only: persist new room rules, reset every purse, broadcast a snapshot.

        Ranges are checked by the caller (rooms/rules.py); this enforces who and when.
        """
        state = await self.get_or_load_room(code)
        if state is None:
            raise HTTPException(status_code=404, detail="Room not found")
        async with state.lock:
            if user_id != state.host_user_id:
                raise HTTPException(status_code=403, detail="Only the host can change the room rules")
            if state.status != "LOBBY":
                raise HTTPException(
                    status_code=409, detail="Rules are locked once the auction has started"
                )

            async with self.session_factory() as session:
                room = await session.get(Room, state.room_id)
                if room is None:
                    raise HTTPException(status_code=404, detail="Room not found")
                room.starting_purse = new_rules["starting_purse"]
                room.min_squad_size = new_rules["min_squad_size"]
                room.max_squad_size = new_rules["max_squad_size"]
                room.max_overseas = new_rules["max_overseas"]
                room.default_bid_timer = new_rules["default_bid_timer"]
                parts_res = await session.execute(
                    select(RoomParticipant).where(RoomParticipant.room_id == state.room_id)
                )
                for p in parts_res.scalars().all():
                    p.remaining_purse = new_rules["starting_purse"]

                await session.commit()

            state.rules = replace(
                state.rules,
                starting_purse=new_rules["starting_purse"],
                min_squad_size=new_rules["min_squad_size"],
                max_squad_size=new_rules["max_squad_size"],
                max_overseas=new_rules["max_overseas"],
                default_bid_timer=new_rules["default_bid_timer"],
            )
            for order in state.set_names:
                state.set_timers[order] = new_rules["default_bid_timer"]
            state.current_set_timer_seconds = new_rules["default_bid_timer"]
            for p in state.participants.values():
                p.remaining_purse = new_rules["starting_purse"]

            snapshot = await self._build_snapshot_unlocked(state)
        await self._broadcast(state, {"type": "ROOM_SNAPSHOT", "data": snapshot})
        return snapshot

    async def build_snapshot(self, code: str) -> dict[str, Any] | None:
        state = await self.get_or_load_room(code)
        if state is None:
            return None
        async with state.lock:
            return await self._build_snapshot_unlocked(state)

    async def _build_snapshot_unlocked(self, state: RoomRuntimeState) -> dict[str, Any]:
        async with self.session_factory() as session:
            rp_res = await session.execute(
                select(RoomPlayer).where(RoomPlayer.room_id == state.room_id)
            )
            room_players = rp_res.scalars().all()

        set_stats: dict[int, dict[str, Any]] = {}
        total_pending = 0
        for rp in room_players:
            bucket = set_stats.setdefault(
                rp.set_order,
                {
                    "set_order": rp.set_order,
                    "set_name": rp.set_name,
                    "total": 0,
                    "pending": 0,
                    "sold": 0,
                    "unsold": 0,
                },
            )
            bucket["total"] += 1
            if rp.status == "PENDING":
                bucket["pending"] += 1
                total_pending += 1
            elif rp.status == "SOLD":
                bucket["sold"] += 1
            elif rp.status == "UNSOLD":
                bucket["unsold"] += 1

        set_progress = [set_stats[k] for k in sorted(set_stats)]
        remaining_in_set = (
            set_stats[state.current_set_order]["pending"]
            if state.current_set_order in set_stats
            else 0
        )

        participants_out = []
        for pid in sorted(state.participants):
            p = state.participants[pid]
            max_allowed = compute_max_allowed_bid(
                remaining_purse=p.remaining_purse,
                min_squad_size=state.rules.min_squad_size,
                players_bought_count=p.players_bought_count,
                lowest_set_base_price=state.rules.lowest_set_base_price,
            )
            participants_out.append(
                {
                    "id": p.participant_id,
                    "user_id": p.user_id,
                    "username": p.username,
                    "team_name": p.team_name,
                    "remaining_purse": p.remaining_purse,
                    "players_bought_count": p.players_bought_count,
                    "overseas_bought_count": p.overseas_bought_count,
                    "max_allowed_bid": max(0, max_allowed),
                    "is_connected": len(state.connections.get(p.user_id, [])) > 0,
                    "is_passed": p.participant_id in state.passed_participant_ids,
                    "bought_players": [
                        {
                            "room_player_id": bp.room_player_id,
                            "player_id": bp.player_id,
                            "name": bp.name,
                            "role": bp.role,
                            "country": bp.country,
                            "is_overseas": bp.is_overseas,
                            "sold_price": bp.sold_price,
                        }
                        for bp in p.bought_players
                    ],
                }
            )

        required_next_bid: int | None = None
        if state.current_player is not None:
            required_next_bid = compute_required_next_bid(
                state.current_player.effective_base_price,
                state.current_bid,
            )

        highest_team_name = None
        if (
            state.highest_bidder_participant_id is not None
            and state.highest_bidder_participant_id in state.participants
        ):
            highest_team_name = state.participants[state.highest_bidder_participant_id].team_name

        return {
            "room_id": state.room_id,
            "code": state.code,
            "host_user_id": state.host_user_id,
            "status": state.status,
            "starting_purse": state.rules.starting_purse,
            "min_squad_size": state.rules.min_squad_size,
            "max_squad_size": state.rules.max_squad_size,
            "max_overseas": state.rules.max_overseas,
            "default_bid_timer": state.rules.default_bid_timer,
            "lowest_set_base_price": state.rules.lowest_set_base_price,
            "current_set_order": state.current_set_order,
            "current_set_name": state.current_set_name,
            "participants": participants_out,
            "current_player": state.current_player.to_dict() if state.current_player else None,
            "current_bid": state.current_bid,
            "required_next_bid": required_next_bid,
            "highest_bidder_participant_id": state.highest_bidder_participant_id,
            "highest_bidder_team_name": highest_team_name,
            "timer_remaining": state.timer_remaining,
            "timer_duration": state.timer_duration,
            "passed_participant_ids": sorted(state.passed_participant_ids),
            "bid_history": list(state.bid_history),
            "remaining_players_in_set": remaining_in_set,
            "total_pending_players": total_pending,
            "set_progress": set_progress,
        }

    async def connect(self, code: str, user_id: int, websocket: WebSocket) -> RoomRuntimeState | None:
        state = await self.get_or_load_room(code)
        if state is None:
            return None

        async with state.lock:
            if user_id not in state.participants_by_user:
                return None

            sockets = state.connections.setdefault(user_id, [])
            sockets.append(websocket)
            if user_id not in state.connection_order:
                state.connection_order.append(user_id)

            if user_id == state.host_user_id and state.host_disconnect_task is not None:
                if not state.host_disconnect_task.done():
                    state.host_disconnect_task.cancel()
                state.host_disconnect_task = None

            away_task = state.away_tasks.pop(user_id, None)
            if away_task is not None and not away_task.done():
                away_task.cancel()
            state.away_participant_ids.discard(state.participants_by_user[user_id])

            resume_events: list[dict[str, Any]] = []
            if state.auto_paused and state.status == "PAUSED" and state.online_team_count() >= 2:
                await self._auto_resume_unlocked(state, resume_events)

            snapshot = await self._build_snapshot_unlocked(state)

        await self._send_safe(websocket, {"type": "ROOM_SNAPSHOT", "data": snapshot})
        await self._broadcast(
            state,
            {
                "type": "PARTICIPANT_STATUS",
                "user_id": user_id,
                "is_connected": True,
            },
            exclude_ws=websocket,
        )
        for ev in resume_events:
            await self._broadcast(state, ev)
        return state

    async def disconnect(self, code: str, user_id: int, websocket: WebSocket) -> None:
        state = self.get_room_if_loaded(code)
        if state is None:
            return

        still_connected = True
        async with state.lock:
            sockets = state.connections.get(user_id, [])
            if websocket in sockets:
                sockets.remove(websocket)
            if not sockets:
                state.connections.pop(user_id, None)
                if user_id in state.connection_order:
                    state.connection_order.remove(user_id)
                still_connected = False

                if user_id == state.host_user_id and state.status == "IN_PROGRESS":
                    if state.host_disconnect_task is not None and not state.host_disconnect_task.done():
                        state.host_disconnect_task.cancel()
                    state.host_disconnect_task = asyncio.create_task(
                        self._handle_host_disconnect_grace(state, disconnected_host_id=user_id)
                    )

                old_task = state.away_tasks.pop(user_id, None)
                if old_task is not None and not old_task.done():
                    old_task.cancel()
                state.away_tasks[user_id] = asyncio.create_task(
                    self._handle_offline_grace(state, user_id)
                )

        if not still_connected:
            await self._broadcast(
                state,
                {
                    "type": "PARTICIPANT_STATUS",
                    "user_id": user_id,
                    "is_connected": False,
                },
            )

    async def _handle_offline_grace(self, state: RoomRuntimeState, user_id: int) -> None:
        """After a short grace, stop waiting on a team that went offline or left.

        The team is not marked as passed: if it reconnects it can bid again on
        the same lot. If every team still online is done, the lot ends now.
        """
        try:
            await asyncio.sleep(self.offline_grace_seconds)
        except asyncio.CancelledError:
            return

        outgoing: list[dict[str, Any]] = []
        async with state.lock:
            if user_id in state.connections:
                return
            state.away_tasks.pop(user_id, None)
            pid = state.participants_by_user.get(user_id)
            if pid is None:
                return
            state.away_participant_ids.add(pid)

            if state.status == "IN_PROGRESS" and state.online_team_count() < 2:
                await self._auto_pause_unlocked(state, outgoing)
            elif state.status != "IN_PROGRESS" or state.current_player is None:
                pass
            else:
                await self._fast_forward_if_done_unlocked(state, outgoing)

        for ev in outgoing:
            await self._broadcast(state, ev)

    async def _auto_pause_unlocked(
        self, state: RoomRuntimeState, outgoing: list[dict[str, Any]]
    ) -> None:
        """Stop bidding while only one team (or none) is online; resumes on its own."""
        state.timer.cancel()
        state.status = "PAUSED"
        state.auto_paused = True
        async with self.session_factory() as session:
            room = await session.get(Room, state.room_id)
            if room is not None:
                room.status = "PAUSED"
                await session.commit()
        outgoing.append(
            {
                "type": "AUCTION_PAUSED",
                "timer_remaining": state.timer_remaining,
                "reason": "Only one team is online. Bidding resumes when another team is back",
            }
        )

    async def _auto_resume_unlocked(
        self, state: RoomRuntimeState, outgoing: list[dict[str, Any]]
    ) -> None:
        state.auto_paused = False
        state.status = "IN_PROGRESS"
        async with self.session_factory() as session:
            room = await session.get(Room, state.room_id)
            if room is not None:
                room.status = "IN_PROGRESS"
                await session.commit()
        outgoing.append({"type": "AUCTION_RESUMED", "timer_remaining": state.timer_remaining})
        if state.current_player is not None:
            self._start_countdown_unlocked(state)
        else:
            await self._advance_loop_unlocked(state, outgoing)

    async def _next_lot_after_result_unlocked(
        self, state: RoomRuntimeState, outgoing: list[dict[str, Any]]
    ) -> None:
        """After a SOLD/UNSOLD, put the next player up.

        The result goes out to everyone straight away (the caller broadcasts
        `outgoing` as soon as the lock is released). The next player follows
        after RESULT_PAUSE_SECONDS, so the SOLD/UNSOLD moment shows on time and
        clicks meant for the last player can't land on the next one.
        """
        if self.result_pause_seconds <= 0:
            await self._advance_loop_unlocked(state, outgoing)
            return
        if state.next_lot_task is not None and not state.next_lot_task.done():
            state.next_lot_task.cancel()

        async def _later() -> None:
            try:
                await asyncio.sleep(self.result_pause_seconds)
            except asyncio.CancelledError:
                return
            later_out: list[dict[str, Any]] = []
            async with state.lock:
                # Paused meanwhile, or a resume already put someone up: nothing to do.
                if state.status != "IN_PROGRESS" or state.current_player is not None:
                    return
                await self._advance_loop_unlocked(state, later_out)
            for ev in later_out:
                await self._broadcast(state, ev)

        state.next_lot_task = asyncio.create_task(_later())

    async def _fast_forward_if_done_unlocked(
        self, state: RoomRuntimeState, outgoing: list[dict[str, Any]]
    ) -> None:
        if state.current_player is None:
            return
        fast_outcome = check_fast_forward_outcome(
            participants=[p.to_bidder_snapshot() for p in state.participants.values()],
            player=state.current_player.to_block_snapshot(),
            rules=state.rules,
            current_bid=state.current_bid,
            highest_bidder_participant_id=state.highest_bidder_participant_id,
            passed_participant_ids=state.skipped_participant_ids(),
        )
        if fast_outcome is not None:
            state.timer.cancel()
            await self._finalize_current_player_unlocked(state, fast_outcome, outgoing)
            await self._next_lot_after_result_unlocked(state, outgoing)

    async def _handle_host_disconnect_grace(
        self,
        state: RoomRuntimeState,
        disconnected_host_id: int,
    ) -> None:
        try:
            await asyncio.sleep(self.host_grace_seconds)
        except asyncio.CancelledError:
            return

        events_to_broadcast: list[dict[str, Any]] = []
        async with state.lock:
            if (
                not (state.status == "IN_PROGRESS" or state.auto_paused)
                or state.host_user_id != disconnected_host_id
                or disconnected_host_id in state.connections
            ):
                return

            state.timer.cancel()
            state.status = "PAUSED"

            new_host_id = state.connection_order[0] if state.connection_order else None
            async with self.session_factory() as session:
                room = await session.get(Room, state.room_id)
                if room is not None:
                    room.status = "PAUSED"
                    if new_host_id is not None and new_host_id != state.host_user_id:
                        room.host_user_id = new_host_id
                    await session.commit()

            if new_host_id is not None and new_host_id != state.host_user_id:
                state.host_user_id = new_host_id
                new_host_pid = state.participants_by_user.get(new_host_id)
                new_host_team = (
                    state.participants[new_host_pid].team_name
                    if new_host_pid and new_host_pid in state.participants
                    else ""
                )
                events_to_broadcast.append(
                    {
                        "type": "HOST_TRANSFERRED",
                        "host_user_id": new_host_id,
                        "team_name": new_host_team,
                        "reason": "Previous host disconnected",
                    }
                )

            events_to_broadcast.append(
                {
                    "type": "AUCTION_PAUSED",
                    "timer_remaining": state.timer_remaining,
                    "reason": "Host disconnected; auction auto-paused",
                }
            )

        for ev in events_to_broadcast:
            await self._broadcast(state, ev)

    async def handle_client_event(
        self,
        code: str,
        user_id: int,
        payload: dict[str, Any],
        websocket: WebSocket,
    ) -> None:
        state = self.get_room_if_loaded(code)
        if state is None:
            await self._send_error(websocket, "Room not found")
            return

        event_type = str(payload.get("type", "")).upper()
        if event_type == "START_AUCTION":
            await self.start_auction(state, user_id, websocket)
        elif event_type == "PLACE_BID":
            raw_amount = payload.get("expected_amount")
            if not isinstance(raw_amount, int) or isinstance(raw_amount, bool):
                await self._send_error(websocket, "expected_amount must be an integer (in Lakhs)")
                return
            await self.place_bid(state, user_id, raw_amount, websocket)
        elif event_type == "PASS_PLAYER":
            await self.pass_player(state, user_id, websocket)
        elif event_type == "PAUSE_RESUME":
            await self.toggle_pause_resume(state, user_id, websocket)
        else:
            await self._send_error(websocket, f"Unknown event type '{event_type}'")

    async def start_auction(
        self,
        state: RoomRuntimeState,
        user_id: int,
        websocket: WebSocket | None = None,
    ) -> None:
        outgoing: list[dict[str, Any]] = []
        async with state.lock:
            if user_id != state.host_user_id:
                await self._send_error(websocket, "Only the host can start the auction")
                return
            if state.status != "LOBBY":
                await self._send_error(websocket, f"Cannot start auction from status '{state.status}'")
                return
            if len(state.participants) < settings.MIN_TEAMS_TO_START:
                await self._send_error(
                    websocket,
                    f"At least {settings.MIN_TEAMS_TO_START} teams must join before the auction can start",
                )
                return

            state.status = "IN_PROGRESS"
            async with self.session_factory() as session:
                room = await session.get(Room, state.room_id)
                if room is None:
                    await self._send_error(websocket, "Room not found in database")
                    return
                room.status = "IN_PROGRESS"
                await session.commit()

            await self._advance_loop_unlocked(state, outgoing)

        for ev in outgoing:
            await self._broadcast(state, ev)

    async def toggle_pause_resume(
        self,
        state: RoomRuntimeState,
        user_id: int,
        websocket: WebSocket | None = None,
    ) -> None:
        outgoing: list[dict[str, Any]] = []
        async with state.lock:
            if user_id != state.host_user_id:
                await self._send_error(websocket, "Only the host can pause or resume the auction")
                return

            if state.status == "IN_PROGRESS":
                state.timer.cancel()
                state.status = "PAUSED"
                async with self.session_factory() as session:
                    room = await session.get(Room, state.room_id)
                    if room:
                        room.status = "PAUSED"
                        await session.commit()
                outgoing.append(
                    {
                        "type": "AUCTION_PAUSED",
                        "timer_remaining": state.timer_remaining,
                        "reason": "Paused by host",
                    }
                )
            elif state.status == "PAUSED":
                if state.online_team_count() < 2:
                    await self._send_error(
                        websocket, "Only one team is online. Wait for another team before resuming"
                    )
                    return
                state.auto_paused = False
                state.status = "IN_PROGRESS"
                async with self.session_factory() as session:
                    room = await session.get(Room, state.room_id)
                    if room:
                        room.status = "IN_PROGRESS"
                        await session.commit()
                outgoing.append(
                    {
                        "type": "AUCTION_RESUMED",
                        "timer_remaining": state.timer_remaining,
                    }
                )
                if state.current_player is not None:
                    self._start_countdown_unlocked(state)
                else:
                    await self._advance_loop_unlocked(state, outgoing)
            else:
                await self._send_error(websocket, f"Cannot pause/resume in status '{state.status}'")
                return

        for ev in outgoing:
            await self._broadcast(state, ev)

    async def place_bid(
        self,
        state: RoomRuntimeState,
        user_id: int,
        expected_amount: int,
        websocket: WebSocket | None = None,
    ) -> None:
        outgoing: list[dict[str, Any]] = []
        async with state.lock:
            pid = state.participants_by_user.get(user_id)
            participant = state.participants.get(pid) if pid is not None else None

            validation = validate_bid(
                is_block_active=(state.status == "IN_PROGRESS" and state.current_player is not None),
                participant=participant.to_bidder_snapshot() if participant else None,
                player=state.current_player.to_block_snapshot() if state.current_player else None,
                rules=state.rules,
                current_bid=state.current_bid,
                highest_bidder_participant_id=state.highest_bidder_participant_id,
                passed_participant_ids=state.passed_participant_ids,
                expected_amount=expected_amount,
            )
            if not validation.ok or validation.accepted_amount is None:
                await self._send_error(websocket, validation.error or "Bid rejected")
                return

            assert participant is not None
            assert state.current_player is not None

            accepted = validation.accepted_amount
            state.current_bid = accepted
            state.highest_bidder_participant_id = participant.participant_id
            state.timer_remaining = state.current_set_timer_seconds
            state.timer_duration = state.current_set_timer_seconds
            state.bid_history.append(
                {
                    "participant_id": participant.participant_id,
                    "team_name": participant.team_name,
                    "amount": accepted,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
            next_req = compute_required_next_bid(
                state.current_player.effective_base_price,
                state.current_bid,
            )
            outgoing.append(
                {
                    "type": "BID_ACCEPTED",
                    "room_player_id": state.current_player.room_player_id,
                    "player_id": state.current_player.player_id,
                    "bid_amount": accepted,
                    "participant_id": participant.participant_id,
                    "team_name": participant.team_name,
                    "required_next_bid": next_req,
                    "timer_remaining": state.timer_remaining,
                    "timer_duration": state.timer_duration,
                }
            )

            fast_outcome = check_fast_forward_outcome(
                participants=[p.to_bidder_snapshot() for p in state.participants.values()],
                player=state.current_player.to_block_snapshot(),
                rules=state.rules,
                current_bid=state.current_bid,
                highest_bidder_participant_id=state.highest_bidder_participant_id,
                passed_participant_ids=state.skipped_participant_ids(),
            )
            if fast_outcome is not None:
                state.timer.cancel()
                await self._finalize_current_player_unlocked(state, fast_outcome, outgoing)
                await self._next_lot_after_result_unlocked(state, outgoing)
            else:
                self._start_countdown_unlocked(state)

        for ev in outgoing:
            await self._broadcast(state, ev)

    async def pass_player(
        self,
        state: RoomRuntimeState,
        user_id: int,
        websocket: WebSocket | None = None,
    ) -> None:
        outgoing: list[dict[str, Any]] = []
        async with state.lock:
            pid = state.participants_by_user.get(user_id)
            participant = state.participants.get(pid) if pid is not None else None

            ok, err = validate_pass(
                is_block_active=(state.status == "IN_PROGRESS" and state.current_player is not None),
                participant=participant.to_bidder_snapshot() if participant else None,
                highest_bidder_participant_id=state.highest_bidder_participant_id,
                passed_participant_ids=state.passed_participant_ids,
            )
            if not ok:
                await self._send_error(websocket, err or "Cannot pass")
                return

            assert participant is not None
            assert state.current_player is not None

            state.passed_participant_ids.add(participant.participant_id)
            outgoing.append(
                {
                    "type": "PLAYER_PASSED",
                    "room_player_id": state.current_player.room_player_id,
                    "participant_id": participant.participant_id,
                    "team_name": participant.team_name,
                    "passed_participant_ids": sorted(state.passed_participant_ids),
                }
            )

            fast_outcome = check_fast_forward_outcome(
                participants=[p.to_bidder_snapshot() for p in state.participants.values()],
                player=state.current_player.to_block_snapshot(),
                rules=state.rules,
                current_bid=state.current_bid,
                highest_bidder_participant_id=state.highest_bidder_participant_id,
                passed_participant_ids=state.skipped_participant_ids(),
            )
            if fast_outcome is not None:
                state.timer.cancel()
                await self._finalize_current_player_unlocked(state, fast_outcome, outgoing)
                await self._next_lot_after_result_unlocked(state, outgoing)

        for ev in outgoing:
            await self._broadcast(state, ev)

    def _start_countdown_unlocked(self, state: RoomRuntimeState) -> None:
        async def _on_tick(token: int) -> bool:
            outgoing: list[dict[str, Any]] = []
            keep_going = False
            async with state.lock:
                if (
                    token != state.timer.token
                    or state.status != "IN_PROGRESS"
                    or state.current_player is None
                ):
                    return False

                state.timer_remaining = max(0, state.timer_remaining - 1)
                outgoing.append(
                    {
                        "type": "TIMER_TICK",
                        "room_player_id": state.current_player.room_player_id,
                        "timer_remaining": state.timer_remaining,
                        "timer_duration": state.timer_duration,
                    }
                )
                if state.timer_remaining > 0:
                    keep_going = True
                else:
                    outcome: Literal["SOLD", "UNSOLD"] = (
                        "SOLD" if state.highest_bidder_participant_id is not None else "UNSOLD"
                    )
                    await self._finalize_current_player_unlocked(state, outcome, outgoing)
                    await self._next_lot_after_result_unlocked(state, outgoing)
                    keep_going = False

            for ev in outgoing:
                await self._broadcast(state, ev)
            return keep_going

        state.timer.start(_on_tick)

    async def _finalize_current_player_unlocked(
        self,
        state: RoomRuntimeState,
        outcome: Literal["SOLD", "UNSOLD"],
        outgoing: list[dict[str, Any]],
    ) -> None:
        player = state.current_player
        if player is None:
            return

        now = datetime.now(timezone.utc)
        async with self.session_factory() as session:
            rp = await session.get(RoomPlayer, player.room_player_id)
            if rp is None:
                raise ValueError(f"RoomPlayer {player.room_player_id} missing")

            if outcome == "SOLD" and state.highest_bidder_participant_id is not None:
                buyer = state.participants[state.highest_bidder_participant_id]
                sold_price = state.current_bid if state.current_bid is not None else player.effective_base_price

                buyer.remaining_purse -= sold_price
                buyer.players_bought_count += 1
                if player.is_overseas:
                    buyer.overseas_bought_count += 1
                buyer.bought_players.append(
                    BoughtPlayerRecord(
                        room_player_id=player.room_player_id,
                        player_id=player.player_id,
                        name=player.name,
                        role=player.role,
                        country=player.country,
                        is_overseas=player.is_overseas,
                        sold_price=sold_price,
                    )
                )

                rp.status = "SOLD"
                rp.sold_to_participant_id = buyer.participant_id
                rp.sold_price = sold_price
                rp.sold_at = now

                db_participant = await session.get(RoomParticipant, buyer.participant_id)
                if db_participant is not None:
                    db_participant.remaining_purse = buyer.remaining_purse
                    db_participant.players_bought_count = buyer.players_bought_count
                    db_participant.overseas_bought_count = buyer.overseas_bought_count

                await session.commit()

                max_allowed = compute_max_allowed_bid(
                    remaining_purse=buyer.remaining_purse,
                    min_squad_size=state.rules.min_squad_size,
                    players_bought_count=buyer.players_bought_count,
                    lowest_set_base_price=state.rules.lowest_set_base_price,
                )
                outgoing.append(
                    {
                        "type": "PLAYER_SOLD",
                        "room_player_id": player.room_player_id,
                        "player_id": player.player_id,
                        "player_name": player.name,
                        "role": player.role,
                        "country": player.country,
                        "is_overseas": player.is_overseas,
                        "sold_to_participant_id": buyer.participant_id,
                        "team_name": buyer.team_name,
                        "sold_price": sold_price,
                        "buyer_remaining_purse": buyer.remaining_purse,
                        "buyer_players_bought_count": buyer.players_bought_count,
                        "buyer_overseas_bought_count": buyer.overseas_bought_count,
                        "buyer_max_allowed_bid": max(0, max_allowed),
                    }
                )
            else:
                rp.status = "UNSOLD"
                await session.commit()
                outgoing.append(
                    {
                        "type": "PLAYER_UNSOLD",
                        "room_player_id": player.room_player_id,
                        "player_id": player.player_id,
                        "player_name": player.name,
                    }
                )

        state.current_player = None
        state.current_bid = None
        state.highest_bidder_participant_id = None
        state.passed_participant_ids.clear()
        state.bid_history.clear()

    async def _advance_loop_unlocked(
        self,
        state: RoomRuntimeState,
        outgoing: list[dict[str, Any]],
    ) -> None:
        while True:
            async with self.session_factory() as session:
                res = await session.execute(
                    select(RoomPlayer)
                    .where(RoomPlayer.room_id == state.room_id, RoomPlayer.status == "PENDING")
                    .options(selectinload(RoomPlayer.player))
                )
                pending = res.scalars().all()

                # Nobody can buy anyone who's left (squads full, purses or overseas
                # slots used up): mark the rest unsold in one go and end the auction,
                # instead of putting hundreds of players on the block one by one.
                unsold_remaining = 0
                if pending and not self._anyone_can_buy(state, pending):
                    await session.execute(
                        update(RoomPlayer)
                        .where(RoomPlayer.room_id == state.room_id, RoomPlayer.status == "PENDING")
                        .values(status="UNSOLD")
                    )
                    await session.commit()
                    unsold_remaining = len(pending)
                    pending = []

                if not pending:
                    state.timer.cancel()
                    state.status = "COMPLETED"
                    state.current_player = None
                    state.timer_remaining = 0
                    saved_teams = await save_completed_auction_teams(session, state.room_id)
                    outgoing.append(
                        {
                            "type": "AUCTION_COMPLETED",
                            "unsold_remaining": unsold_remaining,
                            "room_id": state.room_id,
                            "code": state.code,
                            "teams": [
                                {
                                    "team_id": t.id,
                                    "user_id": t.user_id,
                                    "team_name": t.team_name,
                                    "total_spent": t.total_spent,
                                    "remaining_purse": t.remaining_purse,
                                }
                                for t in saved_teams
                            ],
                        }
                    )
                    return

                lowest_set_order = min(rp.set_order for rp in pending)
                pending_in_set = [rp for rp in pending if rp.set_order == lowest_set_order]

                if state.current_set_order != lowest_set_order:
                    state.current_set_order = lowest_set_order
                    state.current_set_name = pending_in_set[0].set_name
                    state.current_set_timer_seconds = state.set_timers.get(
                        lowest_set_order, state.rules.default_bid_timer
                    )
                    room = await session.get(Room, state.room_id)
                    if room is not None:
                        room.current_set_order = lowest_set_order
                        await session.commit()

                    outgoing.append(
                        {
                            "type": "SET_STARTED",
                            "set_order": state.current_set_order,
                            "set_name": state.current_set_name,
                            "timer_duration": state.current_set_timer_seconds,
                            "players_count": len(pending_in_set),
                        }
                    )

            chosen = random.choice(pending_in_set)
            assert chosen.player is not None

            state.current_player = ActivePlayerRuntime(
                room_player_id=chosen.id,
                player_id=chosen.player_id,
                name=chosen.player.name,
                role=chosen.player.role,
                country=chosen.player.country,
                is_overseas=chosen.player.is_overseas,
                set_order=chosen.set_order,
                set_name=chosen.set_name,
                effective_base_price=chosen.effective_base_price,
                ovr=chosen.player.ovr,
                batting_position=chosen.player.batting_position,
                sim_stats=chosen.player.sim_stats,
            )
            state.current_bid = None
            state.highest_bidder_participant_id = None
            state.passed_participant_ids.clear()
            state.bid_history.clear()
            state.timer_duration = state.current_set_timer_seconds
            state.timer_remaining = state.current_set_timer_seconds

            outgoing.append(
                {
                    "type": "NEW_PLAYER",
                    "player": state.current_player.to_dict(),
                    "required_next_bid": chosen.effective_base_price,
                    "timer_remaining": state.timer_remaining,
                    "timer_duration": state.timer_duration,
                    "remaining_players_in_set": len(pending_in_set),
                }
            )

            # If zero participants in the room can legally afford/fit this player, mark UNSOLD immediately
            immediate_outcome = check_fast_forward_outcome(
                participants=[p.to_bidder_snapshot() for p in state.participants.values()],
                player=state.current_player.to_block_snapshot(),
                rules=state.rules,
                current_bid=None,
                highest_bidder_participant_id=None,
                passed_participant_ids=state.passed_participant_ids,
            )
            if immediate_outcome == "UNSOLD":
                await self._finalize_current_player_unlocked(state, "UNSOLD", outgoing)
                continue

            self._start_countdown_unlocked(state)
            return

    @staticmethod
    def _anyone_can_buy(state: RoomRuntimeState, pending: list[RoomPlayer]) -> bool:
        """True if at least one team could still legally buy at least one pending player."""
        rules = state.rules
        cheapest_local = min(
            (rp.effective_base_price for rp in pending if not (rp.player and rp.player.is_overseas)),
            default=None,
        )
        cheapest_overseas = min(
            (rp.effective_base_price for rp in pending if rp.player and rp.player.is_overseas),
            default=None,
        )
        for p in state.participants.values():
            if p.players_bought_count >= rules.max_squad_size:
                continue
            budget = min(
                p.remaining_purse,
                compute_max_allowed_bid(
                    remaining_purse=p.remaining_purse,
                    min_squad_size=rules.min_squad_size,
                    players_bought_count=p.players_bought_count,
                    lowest_set_base_price=rules.lowest_set_base_price,
                ),
            )
            if cheapest_local is not None and cheapest_local <= budget:
                return True
            if (
                cheapest_overseas is not None
                and p.overseas_bought_count < rules.max_overseas
                and cheapest_overseas <= budget
            ):
                return True
        return False

    async def _send_safe(self, websocket: WebSocket | None, message: dict[str, Any]) -> None:
        if websocket is None:
            return
        try:
            await websocket.send_json(message)
        except Exception:
            pass

    async def _send_error(self, websocket: WebSocket | None, detail: str) -> None:
        await self._send_safe(websocket, {"type": "ERROR", "detail": detail})

    async def _broadcast(
        self,
        state: RoomRuntimeState,
        message: dict[str, Any],
        exclude_ws: WebSocket | None = None,
    ) -> None:
        targets: list[WebSocket] = []
        for sockets in state.connections.values():
            for ws in sockets:
                if ws is not exclude_ws:
                    targets.append(ws)
        for ws in targets:
            await self._send_safe(ws, message)
