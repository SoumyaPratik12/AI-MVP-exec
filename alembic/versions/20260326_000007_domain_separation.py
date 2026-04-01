from alembic import op  # type: ignore[attr-defined]
import sqlalchemy as sa

revision = "20260326_000007"
down_revision = "20260325_000006"
branch_labels = None
depends_on = None


def _inspector():
    return sa.inspect(op.get_bind())


def _has_table(name):
    return _inspector().has_table(name)


def _has_column(table, col):
    if not _has_table(table):
        return False
    return any(c["name"] == col for c in _inspector().get_columns(table))


def upgrade() -> None:
    for table in ("task_items", "initiatives", "outcomes", "workflow_rules"):
        if _has_table(table) and not _has_column(table, "domain"):
            with op.batch_alter_table(table) as batch_op:
                batch_op.add_column(
                    sa.Column("domain", sa.String(20), nullable=False, server_default="SHARED")
                )


def downgrade() -> None:
    for table in ("task_items", "initiatives", "outcomes", "workflow_rules"):
        if _has_table(table) and _has_column(table, "domain"):
            with op.batch_alter_table(table) as batch_op:
                batch_op.drop_column("domain")
