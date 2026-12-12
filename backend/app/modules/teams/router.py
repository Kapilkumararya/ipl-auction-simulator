from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.teams.schemas import PaginatedTeamsOut, TeamDetailOut
from app.modules.teams.service import get_latest_user_team, get_team_by_id, get_user_teams

router = APIRouter(prefix="/api", tags=["teams"])


@router.get("/users/me/teams", response_model=PaginatedTeamsOut)
async def list_my_teams(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaginatedTeamsOut:
    return await get_user_teams(db, current_user.id, limit=limit, offset=offset)


@router.get("/users/me/teams/latest", response_model=TeamDetailOut)
async def my_latest_team(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TeamDetailOut:
    return await get_latest_user_team(db, current_user.id)


@router.get("/teams/{team_id}", response_model=TeamDetailOut)
async def team_detail(
    team_id: int,
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TeamDetailOut:
    return await get_team_by_id(db, team_id)
