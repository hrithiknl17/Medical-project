"""Initial schema - users, sessions, jobs, papers

Revision ID: 001
Revises: 
Create Date: 2024-01-01 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create UUID extension
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
    op.execute('CREATE EXTENSION IF NOT EXISTS "pg_trgm"')

    # Users table
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("query_count", sa.Integer(), server_default="0"),
        sa.Column("job_count", sa.Integer(), server_default="0"),
    )
    op.create_index("idx_users_email", "users", ["email"])

    # Sessions table
    op.create_table(
        "sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
        sa.Column("query", sa.Text(), nullable=False),
        sa.Column("response", postgresql.JSONB(), nullable=True),
        sa.Column("citations", postgresql.JSONB(), server_default="[]"),
        sa.Column("entities_count", sa.Integer(), server_default="0"),
        sa.Column("relationships_count", sa.Integer(), server_default="0"),
        sa.Column("duration_ms", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("idx_sessions_user_id", "sessions", ["user_id"])
    op.create_index("idx_sessions_created_at", "sessions", ["created_at"])

    # Ingestion jobs table
    op.create_table(
        "ingestion_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(50), server_default="pending"),
        sa.Column("query", sa.Text(), nullable=True),
        sa.Column("pmids", postgresql.ARRAY(sa.String()), nullable=True),
        sa.Column("total_count", sa.Integer(), server_default="0"),
        sa.Column("completed_count", sa.Integer(), server_default="0"),
        sa.Column("failed_count", sa.Integer(), server_default="0"),
        sa.Column("skipped_count", sa.Integer(), server_default="0"),
        sa.Column("entities_created", sa.Integer(), server_default="0"),
        sa.Column("relationships_created", sa.Integer(), server_default="0"),
        sa.Column("error_log", postgresql.JSONB(), server_default="[]"),
        sa.Column("callback_url", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("idx_jobs_status", "ingestion_jobs", ["status"])
    op.create_index("idx_jobs_user_id", "ingestion_jobs", ["user_id"])
    op.create_index("idx_jobs_created_at", "ingestion_jobs", ["created_at"])

    # Papers table
    op.create_table(
        "papers",
        sa.Column("pmid", sa.String(20), primary_key=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("abstract", sa.Text(), nullable=True),
        sa.Column("abstract_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("authors", postgresql.ARRAY(sa.String()), nullable=True),
        sa.Column("journal", sa.String(500), nullable=True),
        sa.Column("publication_date", sa.DateTime(), nullable=True),
        sa.Column("doi", sa.String(255), nullable=True),
        sa.Column("mesh_terms", postgresql.ARRAY(sa.String()), nullable=True),
        sa.Column("keywords", postgresql.ARRAY(sa.String()), nullable=True),
        sa.Column("entity_count", sa.Integer(), server_default="0"),
        sa.Column("relationship_count", sa.Integer(), server_default="0"),
        sa.Column("processed", sa.Boolean(), server_default="false"),
        sa.Column("ingested_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("idx_papers_abstract_hash", "papers", ["abstract_hash"])
    op.create_index("idx_papers_processed", "papers", ["processed"])

    # Create updated_at trigger function
    op.execute("""
        CREATE OR REPLACE FUNCTION update_updated_at_column()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.updated_at = NOW();
            RETURN NEW;
        END;
        $$ language 'plpgsql';
    """)

    # Create trigger for users
    op.execute("""
        CREATE TRIGGER update_users_updated_at
            BEFORE UPDATE ON users
            FOR EACH ROW
            EXECUTE FUNCTION update_updated_at_column();
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS update_users_updated_at ON users")
    op.execute("DROP FUNCTION IF EXISTS update_updated_at_column()")
    op.drop_table("papers")
    op.drop_table("ingestion_jobs")
    op.drop_table("sessions")
    op.drop_table("users")
