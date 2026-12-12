from typing import Any

from pydantic import BaseModel, Field, model_validator

from app.core.config import settings


class CreateRoomRequest(BaseModel):
    team_name: str = Field(..., min_length=2, max_length=80)
    starting_purse: int = Field(default=settings.DEFAULT_STARTING_PURSE, gt=0)
    min_squad_size: int = Field(default=settings.DEFAULT_MIN_SQUAD_SIZE, ge=1, le=30)
    max_squad_size: int = Field(default=settings.DEFAULT_MAX_SQUAD_SIZE, ge=1, le=35)
    max_overseas: int = Field(default=settings.DEFAULT_MAX_OVERSEAS, ge=0, le=25)
    default_bid_timer: int = Field(default=settings.DEFAULT_BID_TIMER, ge=3, le=120)

    @model_validator(mode="after")
    def validate_limits(self) -> "CreateRoomRequest":
        self.team_name = self.team_name.strip()
        if not self.team_name:
            raise ValueError("team_name cannot be blank")
        # Range checks live in rooms/rules.py so the Lobby gets a readable 400.
        return self


class UpdateRoomRulesRequest(BaseModel):
    """Host-only: change the rules while the room is still in the waiting room."""

    starting_purse: int = Field(..., gt=0)
    min_squad_size: int = Field(..., ge=1, le=30)
    max_squad_size: int = Field(..., ge=1, le=35)
    max_overseas: int = Field(..., ge=0, le=25)
    default_bid_timer: int = Field(..., ge=3, le=120)


class JoinRoomRequest(BaseModel):
    team_name: str = Field(..., min_length=2, max_length=80)

    @model_validator(mode="after")
    def strip_team_name(self) -> "JoinRoomRequest":
        self.team_name = self.team_name.strip()
        if not self.team_name:
            raise ValueError("team_name cannot be blank")
        return self


class BoughtPlayerOut(BaseModel):
    room_player_id: int
    player_id: int
    name: str
    role: str
    country: str
    is_overseas: bool
    sold_price: int


class ParticipantOut(BaseModel):
    id: int
    user_id: int
    username: str
    team_name: str
    remaining_purse: int
    players_bought_count: int
    overseas_bought_count: int
    max_allowed_bid: int
    is_connected: bool
    is_passed: bool
    bought_players: list[BoughtPlayerOut]


class CurrentPlayerOut(BaseModel):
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


class SetProgressOut(BaseModel):
    set_order: int
    set_name: str
    total: int
    pending: int
    sold: int
    unsold: int


class RoomStateResponse(BaseModel):
    room_id: int
    code: str
    host_user_id: int
    status: str
    starting_purse: int
    min_squad_size: int
    max_squad_size: int
    max_overseas: int
    default_bid_timer: int
    lowest_set_base_price: int
    current_set_order: int | None
    current_set_name: str | None
    participants: list[ParticipantOut]
    current_player: CurrentPlayerOut | None
    current_bid: int | None
    required_next_bid: int | None
    highest_bidder_participant_id: int | None
    highest_bidder_team_name: str | None
    timer_remaining: int
    timer_duration: int
    passed_participant_ids: list[int]
    bid_history: list[dict[str, Any]]
    remaining_players_in_set: int
    total_pending_players: int
    set_progress: list[SetProgressOut]


class RoomPlayerOut(BaseModel):
    """One entry of a room's player pool, for the read-only Auction Stats panel."""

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
    status: str  # PENDING, SOLD, UNSOLD
    sold_price: int | None = None
    sold_to_team_name: str | None = None
