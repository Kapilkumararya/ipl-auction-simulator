"""Add code to auction_sets and external_id, ovr, batting_position, game_order to players.

Revision ID: 0002_real_ipl_2027_catalog
Revises: 0001_initial_schema
Create Date: 2026-12-12 17:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_real_ipl_2027_catalog"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("auction_sets", sa.Column("code", sa.String(length=20), nullable=True))
    op.create_index("ix_auction_sets_code", "auction_sets", ["code"], unique=True)

    op.add_column("players", sa.Column("external_id", sa.String(length=40), nullable=True))
    op.add_column("players", sa.Column("ovr", sa.Integer(), nullable=True))
    op.add_column("players", sa.Column("batting_position", sa.String(length=30), nullable=True))
    op.add_column("players", sa.Column("game_order", sa.Integer(), nullable=True))
    op.create_index("ix_players_external_id", "players", ["external_id"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_players_external_id", table_name="players")
    op.drop_column("players", "game_order")
    op.drop_column("players", "batting_position")
    op.drop_column("players", "ovr")
    op.drop_column("players", "external_id")

    op.drop_index("ix_auction_sets_code", table_name="auction_sets")
    op.drop_column("auction_sets", "code")
