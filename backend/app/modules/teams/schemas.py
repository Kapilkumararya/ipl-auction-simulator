from datetime import datetime
from typing import Any

from pydantic import BaseModel


class TeamPlayerOut(BaseModel):
    player_id: int
    name: str
    role: str
    country: str
    is_overseas: bool
    bought_price: int
    sim_stats: dict[str, Any] | None = None


class TeamSummaryOut(BaseModel):
    id: int
    user_id: int
    room_id: int
    team_name: str
    total_spent: int
    remaining_purse: int
    player_count: int
    overseas_count: int
    created_at: datetime


class TeamDetailOut(TeamSummaryOut):
    players: list[TeamPlayerOut]
    role_breakdown: dict[str, int]


class PaginatedTeamsOut(BaseModel):
    items: list[TeamSummaryOut]
    total: int
    limit: int
    offset: int
