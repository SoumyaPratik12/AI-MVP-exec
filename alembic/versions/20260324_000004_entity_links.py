from alembic import op  # type: ignore[attr-defined]
import sqlalchemy as sa

revision = "20260324_000004"
down_revision = "20260324_000003"
branch_labels = None
depends_on = None


def _inspector():
    return sa.inspect(op.get_bind())


def _has_table(table_name: str) -> bool:
    return _inspector().has_table(table_name)


def _index_exists(table_name: str, index_name: str) -> bool:
    return any(ix.get("name") == index_name for ix in _inspector().get_indexes(table_name))


def upgrade() -> None:
    if not _has_table("entity_links"):
        op.create_table(
            "entity_links",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("source_type", sa.String(length=80), nullable=False),
            sa.Column("source_id", sa.Integer(), nullable=False),
            sa.Column("target_type", sa.String(length=80), nullable=False),
            sa.Column("target_id", sa.Integer(), nullable=False),
            sa.Column("link_type", sa.String(length=80), nullable=False),
            sa.Column("metadata_json", sa.Text(), nullable=False, server_default="{}"),
            sa.Column("created_by", sa.String(length=120), nullable=False, server_default="system"),
            sa.UniqueConstraint("source_type", "source_id", "target_type", "target_id", "link_type", name="uq_entity_link_unique"),
        )

    if not _index_exists("entity_links", "ix_entity_links_source"):
        op.create_index("ix_entity_links_source", "entity_links", ["source_type", "source_id"])
    if not _index_exists("entity_links", "ix_entity_links_target"):
        op.create_index("ix_entity_links_target", "entity_links", ["target_type", "target_id"])
    if not _index_exists("entity_links", "ix_entity_links_link_type"):
        op.create_index("ix_entity_links_link_type", "entity_links", ["link_type"])
    if not _index_exists("entity_links", "ix_entity_links_created_at"):
        op.create_index("ix_entity_links_created_at", "entity_links", ["created_at"])


def downgrade() -> None:
    if not _has_table("entity_links"):
        return
    for name in ["ix_entity_links_created_at", "ix_entity_links_link_type", "ix_entity_links_target", "ix_entity_links_source"]:
        if _index_exists("entity_links", name):
            op.drop_index(name, table_name="entity_links")
    op.drop_table("entity_links")
