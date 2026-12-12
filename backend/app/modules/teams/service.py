from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.rooms.models import Room, RoomParticipant, RoomPlayer
from app.modules.teams.models import Team, TeamPlayer
from app.modules.teams.schemas import (
    PaginatedTeamsOut,
    TeamDetailOut,
    TeamPlayerOut,
    TeamSummaryOut,
)


async def save_completed_auction_teams(session: AsyncSession, room_id: int) -> list[Team]:
    """Persist room completion and snapshot every participant's bought squad in one transaction."""
    room = await session.get(Room, room_id)
    if room is None:
        raise ValueError(f"Room {room_id} not found during completion handoff")

    room.status = "COMPLETED"

    existing_teams_res = await session.execute(select(Team).where(Team.room_id == room_id))
    existing_teams = existing_teams_res.scalars().all()
    if existing_teams:
        await session.commit()
        return list(existing_teams)

    participants_res = await session.execute(
        select(RoomParticipant)
        .where(RoomParticipant.room_id == room_id)
        .order_by(RoomParticipant.id.asc())
    )
    participants = participants_res.scalars().all()

    sold_players_res = await session.execute(
        select(RoomPlayer)
        .where(RoomPlayer.room_id == room_id, RoomPlayer.status == "SOLD")
        .order_by(RoomPlayer.sold_at.asc(), RoomPlayer.id.asc())
    )
    sold_players = sold_players_res.scalars().all()

    sold_by_participant: dict[int, list[RoomPlayer]] = {}
    for rp in sold_players:
        if rp.sold_to_participant_id is not None:
            sold_by_participant.setdefault(rp.sold_to_participant_id, []).append(rp)

    created_teams: list[Team] = []
    for participant in participants:
        bought = sold_by_participant.get(participant.id, [])
        total_spent = room.starting_purse - participant.remaining_purse
        team = Team(
            user_id=participant.user_id,
            room_id=room.id,
            team_name=participant.team_name,
            total_spent=total_spent,
            remaining_purse=participant.remaining_purse,
        )
        session.add(team)
        await session.flush()

        for rp in bought:
            session.add(
                TeamPlayer(
                    team_id=team.id,
                    player_id=rp.player_id,
                    bought_price=rp.sold_price or rp.effective_base_price,
                )
            )
        created_teams.append(team)

    await session.commit()
    return created_teams


def _build_team_summary(team: Team) -> TeamSummaryOut:
    overseas_count = sum(1 for tp in team.players if tp.player and tp.player.is_overseas)
    return TeamSummaryOut(
        id=team.id,
        user_id=team.user_id,
        room_id=team.room_id,
        team_name=team.team_name,
        total_spent=team.total_spent,
        remaining_purse=team.remaining_purse,
        player_count=len(team.players),
        overseas_count=overseas_count,
        created_at=team.created_at,
    )


def _build_team_detail(team: Team) -> TeamDetailOut:
    players_out: list[TeamPlayerOut] = []
    role_breakdown = {"BAT": 0, "BOWL": 0, "AR": 0, "WK": 0}
    overseas_count = 0

    for tp in sorted(team.players, key=lambda x: (-x.bought_price, x.id)):
        p = tp.player
        if p is None:
            continue
        if p.role in role_breakdown:
            role_breakdown[p.role] += 1
        if p.is_overseas:
            overseas_count += 1
        players_out.append(
            TeamPlayerOut(
                player_id=p.id,
                name=p.name,
                role=p.role,
                country=p.country,
                is_overseas=p.is_overseas,
                bought_price=tp.bought_price,
                sim_stats=p.sim_stats,
            )
        )

    return TeamDetailOut(
        id=team.id,
        user_id=team.user_id,
        room_id=team.room_id,
        team_name=team.team_name,
        total_spent=team.total_spent,
        remaining_purse=team.remaining_purse,
        player_count=len(players_out),
        overseas_count=overseas_count,
        created_at=team.created_at,
        players=players_out,
        role_breakdown=role_breakdown,
    )


async def get_user_teams(
    session: AsyncSession,
    user_id: int,
    limit: int = 20,
    offset: int = 0,
) -> PaginatedTeamsOut:
    total_res = await session.execute(
        select(func.count(Team.id)).where(Team.user_id == user_id)
    )
    total = int(total_res.scalar_one())

    res = await session.execute(
        select(Team)
        .where(Team.user_id == user_id)
        .options(selectinload(Team.players).selectinload(TeamPlayer.player))
        .order_by(Team.created_at.desc(), Team.id.desc())
        .limit(limit)
        .offset(offset)
    )
    teams = res.scalars().all()
    return PaginatedTeamsOut(
        items=[_build_team_summary(t) for t in teams],
        total=total,
        limit=limit,
        offset=offset,
    )


async def get_latest_user_team(session: AsyncSession, user_id: int) -> TeamDetailOut:
    res = await session.execute(
        select(Team)
        .where(Team.user_id == user_id)
        .options(selectinload(Team.players).selectinload(TeamPlayer.player))
        .order_by(Team.created_at.desc(), Team.id.desc())
        .limit(1)
    )
    team = res.scalar_one_or_none()
    if team is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No saved teams found",
        )
    return _build_team_detail(team)


async def get_team_by_id(session: AsyncSession, team_id: int) -> TeamDetailOut:
    res = await session.execute(
        select(Team)
        .where(Team.id == team_id)
        .options(selectinload(Team.players).selectinload(TeamPlayer.player))
    )
    team = res.scalar_one_or_none()
    if team is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team not found",
        )
    return _build_team_detail(team)
