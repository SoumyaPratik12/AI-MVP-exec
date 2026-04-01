from alembic import op  # type: ignore[attr-defined]
import sqlalchemy as sa

revision = "20260325_000006"
down_revision = "20260324_000005"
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
    if _has_table("workflow_rules") and not _has_column("workflow_rules", "last_evaluated_at"):
        with op.batch_alter_table("workflow_rules") as batch_op:
            batch_op.add_column(sa.Column("last_evaluated_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    if _has_table("workflow_rules") and _has_column("workflow_rules", "last_evaluated_at"):
        with op.batch_alter_table("workflow_rules") as batch_op:
            batch_op.drop_column("last_evaluated_at")
