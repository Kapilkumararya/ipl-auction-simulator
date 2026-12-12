from typing import Any

from sqlalchemy import JSON, Boolean, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class AuctionSet(Base):
    """Master catalog auction set (loaded from auction_sets_with_codes.xlsx or sets.csv)."""

    __tablename__ = "auction_sets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    code: Mapped[str | None] = mapped_column(String(20), unique=True, nullable=True, index=True)
    set_order: Mapped[int] = mapped_column(Integer, unique=True, nullable=False, index=True)
    base_price: Mapped[int] = mapped_column(Integer, nullable=False)  # Integer Lakhs
    bid_timer_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)

    players: Mapped[list["Player"]] = relationship(back_populates="auction_set")


class Player(Base):
    """Master catalog player (loaded from IPL_2027_Game_Ready_Final.csv or players.csv)."""

    __tablename__ = "players"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    external_id: Mapped[str | None] = mapped_column(
        String(40), unique=True, nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(10), nullable=False)  # BAT, BOWL, AR, WK
    country: Mapped[str] = mapped_column(String(80), nullable=False)
    is_overseas: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    set_id: Mapped[int] = mapped_column(
        ForeignKey("auction_sets.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    base_price_override: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ovr: Mapped[int | None] = mapped_column(Integer, nullable=True)
    batting_position: Mapped[str | None] = mapped_column(String(30), nullable=True)
    game_order: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sim_stats: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
    )

    auction_set: Mapped["AuctionSet"] = relationship(back_populates="players")
