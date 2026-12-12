from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class MatchSim(Base):
    """One Match Sim per finished auction room. PICKING until every team locks an XI, then DONE."""

    __tablename__ = "match_sims"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    room_id: Mapped[int] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PICKING")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    lineups: Mapped[list["MatchSimLineup"]] = relationship(
        back_populates="match_sim", cascade="all, delete-orphan"
    )


class MatchSimLineup(Base):
    """A team's playing XI: room_player ids in batting order (index 0 = No. 1)."""

    __tablename__ = "match_sim_lineups"
    __table_args__ = (
        UniqueConstraint("match_sim_id", "participant_id", name="uq_match_sim_lineups_participant"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_sim_id: Mapped[int] = mapped_column(
        ForeignKey("match_sims.id", ondelete="CASCADE"), nullable=False, index=True
    )
    participant_id: Mapped[int] = mapped_column(
        ForeignKey("room_participants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    room_player_ids: Mapped[list[Any]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), nullable=False
    )
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)

    match_sim: Mapped["MatchSim"] = relationship(back_populates="lineups")
