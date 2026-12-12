"""Initial 8-table schema for IPL Auction Simulator.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-12 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("username", sa.String(length=50), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_username", "users", ["username"], unique=True)

    op.create_table(
        "auction_sets",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("set_order", sa.Integer(), nullable=False),
        sa.Column("base_price", sa.Integer(), nullable=False),
        sa.Column("bid_timer_seconds", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_auction_sets_name", "auction_sets", ["name"], unique=True)
    op.create_index("ix_auction_sets_set_order", "auction_sets", ["set_order"], unique=True)

    op.create_table(
        "players",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("role", sa.String(length=10), nullable=False),
        sa.Column("country", sa.String(length=80), nullable=False),
        sa.Column("is_overseas", sa.Boolean(), nullable=False),
        sa.Column("set_id", sa.Integer(), nullable=False),
        sa.Column("base_price_override", sa.Integer(), nullable=True),
        sa.Column(
            "sim_stats",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(["set_id"], ["auction_sets.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_players_name", "players", ["name"], unique=True)
    op.create_index("ix_players_set_id", "players", ["set_id"], unique=False)

    op.create_table(
        "rooms",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=6), nullable=False),
        sa.Column("host_user_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("starting_purse", sa.Integer(), nullable=False),
        sa.Column("min_squad_size", sa.Integer(), nullable=False),
        sa.Column("max_squad_size", sa.Integer(), nullable=False),
        sa.Column("max_overseas", sa.Integer(), nullable=False),
        sa.Column("default_bid_timer", sa.Integer(), nullable=False),
        sa.Column("current_set_order", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["host_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_rooms_code", "rooms", ["code"], unique=True)
    op.create_index("ix_rooms_status", "rooms", ["status"], unique=False)

    op.create_table(
        "room_participants",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("room_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("team_name", sa.String(length=80), nullable=False),
        sa.Column("remaining_purse", sa.Integer(), nullable=False),
        sa.Column("players_bought_count", sa.Integer(), nullable=False),
        sa.Column("overseas_bought_count", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("room_id", "team_name", name="uq_room_participants_team_name"),
        sa.UniqueConstraint("room_id", "user_id", name="uq_room_participants_user"),
    )
    op.create_index("ix_room_participants_room_id", "room_participants", ["room_id"], unique=False)
    op.create_index("ix_room_participants_user_id", "room_participants", ["user_id"], unique=False)

    op.create_table(
        "room_players",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("room_id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column("set_order", sa.Integer(), nullable=False),
        sa.Column("set_name", sa.String(length=100), nullable=False),
        sa.Column("effective_base_price", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("sold_to_participant_id", sa.Integer(), nullable=True),
        sa.Column("sold_price", sa.Integer(), nullable=True),
        sa.Column("sold_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["player_id"], ["players.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["sold_to_participant_id"], ["room_participants.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("room_id", "player_id", name="uq_room_players_room_player"),
    )
    op.create_index("ix_room_players_player_id", "room_players", ["player_id"], unique=False)
    op.create_index("ix_room_players_room_id", "room_players", ["room_id"], unique=False)
    op.create_index("ix_room_players_set_order", "room_players", ["set_order"], unique=False)
    op.create_index(
        "ix_room_players_sold_to_participant_id",
        "room_players",
        ["sold_to_participant_id"],
        unique=False,
    )
    op.create_index("ix_room_players_status", "room_players", ["status"], unique=False)

    op.create_table(
        "teams",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("room_id", sa.Integer(), nullable=False),
        sa.Column("team_name", sa.String(length=80), nullable=False),
        sa.Column("total_spent", sa.Integer(), nullable=False),
        sa.Column("remaining_purse", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("room_id", "user_id", name="uq_teams_room_user"),
    )
    op.create_index("ix_teams_created_at", "teams", ["created_at"], unique=False)
    op.create_index("ix_teams_room_id", "teams", ["room_id"], unique=False)
    op.create_index("ix_teams_user_id", "teams", ["user_id"], unique=False)

    op.create_table(
        "team_players",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column("bought_price", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["player_id"], ["players.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_team_players_player_id", "team_players", ["player_id"], unique=False)
    op.create_index("ix_team_players_team_id", "team_players", ["team_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_team_players_team_id", table_name="team_players")
    op.drop_index("ix_team_players_player_id", table_name="team_players")
    op.drop_table("team_players")
    op.drop_index("ix_teams_user_id", table_name="teams")
    op.drop_index("ix_teams_room_id", table_name="teams")
    op.drop_index("ix_teams_created_at", table_name="teams")
    op.drop_table("teams")
    op.drop_index("ix_room_players_status", table_name="room_players")
    op.drop_index("ix_room_players_sold_to_participant_id", table_name="room_players")
    op.drop_index("ix_room_players_set_order", table_name="room_players")
    op.drop_index("ix_room_players_room_id", table_name="room_players")
    op.drop_index("ix_room_players_player_id", table_name="room_players")
    op.drop_table("room_players")
    op.drop_index("ix_room_participants_user_id", table_name="room_participants")
    op.drop_index("ix_room_participants_room_id", table_name="room_participants")
    op.drop_table("room_participants")
    op.drop_index("ix_rooms_status", table_name="rooms")
    op.drop_index("ix_rooms_code", table_name="rooms")
    op.drop_table("rooms")
    op.drop_index("ix_players_set_id", table_name="players")
    op.drop_index("ix_players_name", table_name="players")
    op.drop_table("players")
    op.drop_index("ix_auction_sets_set_order", table_name="auction_sets")
    op.drop_index("ix_auction_sets_name", table_name="auction_sets")
    op.drop_table("auction_sets")
    op.drop_index("ix_users_username", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
