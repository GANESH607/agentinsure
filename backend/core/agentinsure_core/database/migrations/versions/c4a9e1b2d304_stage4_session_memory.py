"""Stage 4 shared session memory table

Revision ID: c4a9e1b2d304
Revises: 8f3d2c1a9b77
Create Date: 2026-12-16
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c4a9e1b2d304"
down_revision: Union[str, None] = "8f3d2c1a9b77"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "session_memories",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("session_key", sa.String(length=128), nullable=False),
        sa.Column(
            "session_id",
            sa.Integer(),
            sa.ForeignKey("sessions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "customer_id",
            sa.Integer(),
            sa.ForeignKey("customers.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("customer_profile", sa.JSON(), nullable=False),
        sa.Column("conversation_history", sa.JSON(), nullable=False),
        sa.Column("previous_questions", sa.JSON(), nullable=False),
        sa.Column("insurance_preferences", sa.JSON(), nullable=False),
        sa.Column("extracted_attributes", sa.JSON(), nullable=False),
        sa.Column("sentiment", sa.String(length=30), server_default="neutral", nullable=False),
        sa.Column("previous_agent_actions", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
    )
    op.create_index("ix_session_memories_session_key", "session_memories", ["session_key"], unique=True)
    op.create_index("ix_session_memories_session_id", "session_memories", ["session_id"], unique=False)
    op.create_index("ix_session_memories_customer_id", "session_memories", ["customer_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_session_memories_customer_id", table_name="session_memories")
    op.drop_index("ix_session_memories_session_id", table_name="session_memories")
    op.drop_index("ix_session_memories_session_key", table_name="session_memories")
    op.drop_table("session_memories")
