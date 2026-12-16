"""Stage 2 RAG policy and chunk metadata

Revision ID: 8f3d2c1a9b77
Revises: e70e866267f2
Create Date: 2026-12-11
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "8f3d2c1a9b77"
down_revision: Union[str, None] = "e70e866267f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("policies") as batch_op:
        batch_op.alter_column("customer_id", existing_type=sa.Integer(), nullable=True)
        batch_op.alter_column("policy_number", existing_type=sa.String(length=100), nullable=True)
        batch_op.add_column(sa.Column("insurer", sa.String(length=200), nullable=True))
        batch_op.add_column(sa.Column("product_name", sa.String(length=200), nullable=True))
        batch_op.add_column(sa.Column("insurance_type", sa.String(length=50), nullable=True))
        batch_op.add_column(sa.Column("source_filename", sa.String(length=300), nullable=True))
        batch_op.add_column(sa.Column("source_url", sa.String(length=1000), nullable=True))
        batch_op.add_column(sa.Column("document_title", sa.String(length=300), nullable=True))
        batch_op.add_column(sa.Column("page_count", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("processing_status", sa.String(length=30), server_default="processing", nullable=False))
        batch_op.add_column(sa.Column("uploaded_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False))
        batch_op.create_index("ix_policies_insurer", ["insurer"], unique=False)
        batch_op.create_index("ix_policies_product_name", ["product_name"], unique=False)
        batch_op.create_index("ix_policies_insurance_type", ["insurance_type"], unique=False)
        batch_op.create_index("ix_policies_source_filename", ["source_filename"], unique=False)
        batch_op.create_index("ix_policies_processing_status", ["processing_status"], unique=False)

    with op.batch_alter_table("chunks") as batch_op:
        batch_op.add_column(sa.Column("chunk_text", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("clause_number", sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column("section_title", sa.String(length=300), nullable=True))
        batch_op.add_column(sa.Column("page_number", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("faiss_vector_id", sa.Integer(), nullable=True))
        batch_op.create_index("ix_chunks_clause_number", ["clause_number"], unique=False)
        batch_op.create_index("ix_chunks_section_title", ["section_title"], unique=False)
        batch_op.create_index("ix_chunks_page_number", ["page_number"], unique=False)
        batch_op.create_index("ix_chunks_faiss_vector_id", ["faiss_vector_id"], unique=True)


def downgrade() -> None:
    with op.batch_alter_table("chunks") as batch_op:
        batch_op.drop_index("ix_chunks_faiss_vector_id")
        batch_op.drop_index("ix_chunks_page_number")
        batch_op.drop_index("ix_chunks_section_title")
        batch_op.drop_index("ix_chunks_clause_number")
        batch_op.drop_column("faiss_vector_id")
        batch_op.drop_column("page_number")
        batch_op.drop_column("section_title")
        batch_op.drop_column("clause_number")
        batch_op.drop_column("chunk_text")

    with op.batch_alter_table("policies") as batch_op:
        batch_op.drop_index("ix_policies_processing_status")
        batch_op.drop_index("ix_policies_source_filename")
        batch_op.drop_index("ix_policies_insurance_type")
        batch_op.drop_index("ix_policies_product_name")
        batch_op.drop_index("ix_policies_insurer")
        batch_op.drop_column("uploaded_at")
        batch_op.drop_column("processing_status")
        batch_op.drop_column("page_count")
        batch_op.drop_column("document_title")
        batch_op.drop_column("source_url")
        batch_op.drop_column("source_filename")
        batch_op.drop_column("insurance_type")
        batch_op.drop_column("product_name")
        batch_op.drop_column("insurer")
        batch_op.alter_column("policy_number", existing_type=sa.String(length=100), nullable=False)
        batch_op.alter_column("customer_id", existing_type=sa.Integer(), nullable=False)
