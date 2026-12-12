from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.auth.models import User  # noqa: F401
from app.modules.players.models import Player  # noqa: F401


class Room(Base):
    """Live auction room."""

    __tablename__ = "rooms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(6), unique=True, nullable=False, index=True)
    host_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="LOBBY",
        index=True,
    )  # LOBBY, IN_PROGRESS, PAUSED, COMPLETED
    starting_purse: Mapped[int] = mapped_column(Integer, nullable=False)
    min_squad_size: Mapped[int] = mapped_column(Integer, nullable=False)
    max_squad_size: Mapped[int] = mapped_column(Integer, nullable=False)
    max_overseas: Mapped[int] = mapped_column(Integer, nullable=False)
    default_bid_timer: Mapped[int] = mapped_column(Integer, nullable=False)
    current_set_order: Mapped[int | None] = mapped_column(Integer, nullable=True)

    participants: Mapped[list["RoomParticipant"]] = relationship(
        back_populates="room",
        cascade="all, delete-orphan",
    )
    room_players: Mapped[list["RoomPlayer"]] = relationship(
        back_populates="room",
        cascade="all, delete-orphan",
    )


class RoomParticipant(Base):
    """Participant team inside a live auction room."""

    __tablename__ = "room_participants"
    __table_args__ = (
        UniqueConstraint("room_id", "team_name", name="uq_room_participants_team_name"),
        UniqueConstraint("room_id", "user_id", name="uq_room_participants_user"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    room_id: Mapped[int] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    team_name: Mapped[str] = mapped_column(String(80), nullable=False)
    remaining_purse: Mapped[int] = mapped_column(Integer, nullable=False)
    players_bought_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    overseas_bought_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    room: Mapped["Room"] = relationship(back_populates="participants")
    user = relationship("User")


class RoomPlayer(Base):
    """Snapshotted player pool entry for a specific live auction room."""

    __tablename__ = "room_players"
    __table_args__ = (
        UniqueConstraint("room_id", "player_id", name="uq_room_players_room_player"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    room_id: Mapped[int] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    player_id: Mapped[int] = mapped_column(
        ForeignKey("players.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    set_order: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    set_name: Mapped[str] = mapped_column(String(100), nullable=False)
    effective_base_price: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PENDING",
        index=True,
    )  # PENDING, SOLD, UNSOLD
    sold_to_participant_id: Mapped[int | None] = mapped_column(
        ForeignKey("room_participants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    sold_price: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sold_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    room: Mapped["Room"] = relationship(back_populates="room_players")
    player = relationship("Player")
