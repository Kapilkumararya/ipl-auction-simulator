"""Match Sim: after the auction, every team picks a batting-ordered XI and the
highest team overall wins. Read/write over REST only; the auction socket is untouched."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.matchsim.models import MatchSim, MatchSimLineup
from app.modules.matchsim.schemas import (
    LineupSlotOut,
    MatchSimStateOut,
    MatchSimTeamOut,
    SquadPlayerOut,
    SubmitLineupRequest,
    TeamResultOut,
)
from app.modules.matchsim.scoring import XI_SIZE, phase_for, slot_rating, team_overall
from app.modules.rooms.models import Room, RoomParticipant, RoomPlayer

router = APIRouter(prefix="/api/rooms", tags=["match-sim"])


async def _load_room(db: AsyncSession, code: str) -> Room:
    room = (
        await db.execute(select(Room).where(Room.code == code.strip().upper()))
    ).scalar_one_or_none()
    if room is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found")
    return room


async def _load_sim(db: AsyncSession, room_id: int) -> MatchSim | None:
    return (
        await db.execute(
            select(MatchSim)
            .where(MatchSim.room_id == room_id)
            .options(selectinload(MatchSim.lineups))
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()


async def _participants(db: AsyncSession, room_id: int) -> list[RoomParticipant]:
    return list(
        (
            await db.execute(
                select(RoomParticipant)
                .where(RoomParticipant.room_id == room_id)
                .options(selectinload(RoomParticipant.user))
                .order_by(RoomParticipant.id)
            )
        ).scalars().all()
    )


async def _squads(db: AsyncSession, room_id: int) -> dict[int, list[RoomPlayer]]:
    rows = (
        await db.execute(
            select(RoomPlayer)
            .where(RoomPlayer.room_id == room_id, RoomPlayer.status == "SOLD")
            .options(selectinload(RoomPlayer.player))
            .order_by(RoomPlayer.id)
        )
    ).scalars().all()
    squads: dict[int, list[RoomPlayer]] = {}
    for rp in rows:
        if rp.sold_to_participant_id is not None:
            squads.setdefault(rp.sold_to_participant_id, []).append(rp)
    return squads


def _required(squad_size: int) -> int:
    return min(XI_SIZE, squad_size)


def _everyone_done(sim: MatchSim, participants, squads) -> bool:
    submitted = {lu.participant_id for lu in sim.lineups}
    return all(
        p.id in submitted or not squads.get(p.id) for p in participants
    )


def _build_results(sim: MatchSim, participants, squads) -> tuple[list[TeamResultOut], list[str]]:
    lineups = {lu.participant_id: lu.room_player_ids for lu in sim.lineups}
    scored = []
    for p in participants:
        by_id = {rp.id: rp for rp in squads.get(p.id, [])}
        ids = lineups.get(p.id, [])
        slots: list[LineupSlotOut] = []
        ratings: list[float] = []
        for pos in range(1, XI_SIZE + 1):
            rp = by_id.get(ids[pos - 1]) if pos <= len(ids) else None
            if rp is None:
                slots.append(LineupSlotOut(position=pos, rating=0))
                ratings.append(0.0)
                continue
            rating = slot_rating(rp.player.role, pos, rp.player.ovr, rp.player.sim_stats)
            ratings.append(rating)
            slots.append(
                LineupSlotOut(
                    position=pos,
                    room_player_id=rp.id,
                    name=rp.player.name,
                    role=rp.player.role,
                    is_overseas=rp.player.is_overseas,
                    phase=phase_for(rp.player.role, pos),
                    rating=rating,
                )
            )
        scored.append((team_overall(ratings), p, slots))

    scored.sort(key=lambda t: (-t[0], t[1].id))
    results: list[TeamResultOut] = []
    prev_score, rank = None, 0
    for i, (score, p, slots) in enumerate(scored, start=1):
        if score != prev_score:
            rank, prev_score = i, score
        results.append(
            TeamResultOut(
                rank=rank,
                participant_id=p.id,
                team_name=p.team_name,
                username=p.user.username if p.user else "",
                score=score,
                lineup=slots,
            )
        )
    winners = [r.team_name for r in results if r.rank == 1]
    return results, winners


def _squad_out(rp: RoomPlayer) -> SquadPlayerOut:
    stats = rp.player.sim_stats or {}

    def _int(key):
        v = stats.get(key)
        try:
            return int(v) if v is not None else None
        except (TypeError, ValueError):
            return None

    return SquadPlayerOut(
        room_player_id=rp.id,
        name=rp.player.name,
        role=rp.player.role,
        country=rp.player.country,
        is_overseas=rp.player.is_overseas,
        sold_price=rp.sold_price,
        ovr=rp.player.ovr if rp.player.ovr is not None else _int("ovr"),
        bat_pp=_int("bat_pp"),
        bat_mid=_int("bat_mid"),
        bat_death=_int("bat_death"),
        batting_position=rp.player.batting_position,
    )


async def _state(db: AsyncSession, room: Room, user: User) -> MatchSimStateOut:
    sim = await _load_sim(db, room.id)
    participants = await _participants(db, room.id)
    squads = await _squads(db, room.id)
    me = next((p for p in participants if p.user_id == user.id), None)
    my_squad = squads.get(me.id, []) if me else []
    lineups = {lu.participant_id: lu.room_player_ids for lu in sim.lineups} if sim else {}

    state = MatchSimStateOut(
        room_code=room.code,
        status=sim.status if sim else "NOT_STARTED",
        room_completed=room.status == "COMPLETED",
        is_host=room.host_user_id == user.id,
        xi_size=XI_SIZE,
        my_participant_id=me.id if me else None,
        my_required=_required(len(my_squad)),
        my_squad=[_squad_out(rp) for rp in my_squad],
        my_lineup=lineups.get(me.id) if me else None,
        teams=[
            MatchSimTeamOut(
                participant_id=p.id,
                team_name=p.team_name,
                username=p.user.username if p.user else "",
                squad_size=len(squads.get(p.id, [])),
                submitted=p.id in lineups or not squads.get(p.id),
            )
            for p in participants
        ],
    )
    if sim and sim.status == "DONE":
        state.results, state.winner_team_names = _build_results(sim, participants, squads)
    return state


async def _finish_if_ready(db: AsyncSession, room: Room) -> None:
    sim = await _load_sim(db, room.id)
    if sim is None or sim.status != "PICKING":
        return
    if _everyone_done(sim, await _participants(db, room.id), await _squads(db, room.id)):
        sim.status = "DONE"
        sim.completed_at = datetime.now(timezone.utc)
        await db.commit()


@router.get("/{code}/match-sim", response_model=MatchSimStateOut)
async def get_match_sim(
    code: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MatchSimStateOut:
    room = await _load_room(db, code)
    return await _state(db, room, current_user)


@router.post("/{code}/match-sim/start", response_model=MatchSimStateOut)
async def start_match_sim(
    code: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MatchSimStateOut:
    """Host-only. Opens playing-XI selection for every team once the auction is over."""
    room = await _load_room(db, code)
    if room.host_user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the room owner can start Match Sim")
    if room.status != "COMPLETED":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Match Sim opens once the auction is complete")
    if await _load_sim(db, room.id) is None:
        db.add(MatchSim(room_id=room.id, status="PICKING"))
        try:
            await db.commit()
        except IntegrityError:  # another request started it first
            await db.rollback()
        await _finish_if_ready(db, room)
    return await _state(db, room, current_user)


@router.put("/{code}/match-sim/lineup", response_model=MatchSimStateOut)
async def submit_lineup(
    code: str,
    payload: SubmitLineupRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MatchSimStateOut:
    """Lock in (or change) your playing XI, in batting order. Results appear once every team has locked in."""
    room = await _load_room(db, code)
    sim = await _load_sim(db, room.id)
    if sim is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="The room owner hasn't started Match Sim yet")
    if sim.status != "PICKING":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Match Sim is over; results are final")
    participants = await _participants(db, room.id)
    me = next((p for p in participants if p.user_id == current_user.id), None)
    if me is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You don't have a team in this room")

    squad_ids = {rp.id for rp in (await _squads(db, room.id)).get(me.id, [])}
    ids = payload.room_player_ids
    required = _required(len(squad_ids))
    if len(ids) != required:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Pick exactly {required} players",
        )
    if len(set(ids)) != len(ids):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="A player is picked twice")
    if not set(ids) <= squad_ids:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="You can only pick players you bought")

    existing = next((lu for lu in sim.lineups if lu.participant_id == me.id), None)
    if existing is None:
        db.add(MatchSimLineup(match_sim_id=sim.id, participant_id=me.id, room_player_ids=list(ids)))
    else:
        existing.room_player_ids = list(ids)
        existing.submitted_at = datetime.now(timezone.utc)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Lineup was just saved; try again")
    await _finish_if_ready(db, room)
    return await _state(db, room, current_user)
