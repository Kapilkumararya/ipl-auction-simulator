from typing import Literal

from pydantic import BaseModel, Field


class SquadPlayerOut(BaseModel):
    # No ratings here on purpose: players pick their XI blind (owner's rule).
    room_player_id: int
    name: str
    role: str
    country: str
    is_overseas: bool
    sold_price: int | None = None


class MatchSimTeamOut(BaseModel):
    participant_id: int
    team_name: str
    username: str
    squad_size: int
    submitted: bool


class LineupSlotOut(BaseModel):
    position: int
    room_player_id: int | None = None
    name: str | None = None
    role: str | None = None
    is_overseas: bool = False
    phase: str | None = None  # PP, MID, DEATH, OVR; None for an empty slot
    # Per-player ratings are never sent; only the team overall is revealed.


class TeamResultOut(BaseModel):
    rank: int
    participant_id: int
    team_name: str
    username: str
    score: float
    lineup: list[LineupSlotOut]


class MatchSimStateOut(BaseModel):
    room_code: str
    status: Literal["NOT_STARTED", "PICKING", "DONE"]
    room_completed: bool
    is_host: bool
    xi_size: int
    my_participant_id: int | None = None
    my_required: int = 0
    my_squad: list[SquadPlayerOut] = []
    my_lineup: list[int] | None = None
    teams: list[MatchSimTeamOut] = []
    results: list[TeamResultOut] | None = None
    winner_team_names: list[str] = []


class SubmitLineupRequest(BaseModel):
    room_player_ids: list[int] = Field(..., min_length=1, max_length=11)
