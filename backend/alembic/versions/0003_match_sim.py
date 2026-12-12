"""Add match_sims and match_sim_lineups for Match Sim (playing XI + winner).

Revision ID: 0003_match_sim
Revises: 0002_real_ipl_2027_catalog
Create Date: 2026-12-12 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0003_match_sim"
down_revision: Union[str, None] = "0002_real_ipl_2027_catalog"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "match_sims",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("room_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_match_sims_room_id", "match_sims", ["room_id"], unique=True)

    op.create_table(
        "match_sim_lineups",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("match_sim_id", sa.Integer(), nullable=False),
        sa.Column("participant_id", sa.Integer(), nullable=False),
        sa.Column(
            "room_player_ids",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["match_sim_id"], ["match_sims.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["participant_id"], ["room_participants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("match_sim_id", "participant_id", name="uq_match_sim_lineups_participant"),
    )
    op.create_index("ix_match_sim_lineups_match_sim_id", "match_sim_lineups", ["match_sim_id"])
    op.create_index("ix_match_sim_lineups_participant_id", "match_sim_lineups", ["participant_id"])


def downgrade() -> None:
    op.drop_index("ix_match_sim_lineups_participant_id", table_name="match_sim_lineups")
    op.drop_index("ix_match_sim_lineups_match_sim_id", table_name="match_sim_lineups")
    op.drop_table("match_sim_lineups")
    op.drop_index("ix_match_sims_room_id", table_name="match_sims")
    op.drop_table("match_sims")
