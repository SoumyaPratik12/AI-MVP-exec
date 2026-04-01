from alembic import op  # type: ignore[attr-defined]
import sqlalchemy as sa

revision = "20260324_000003"
down_revision = "20260320_000002"
branch_labels = None
depends_on = None


def _inspector():
    return sa.inspect(op.get_bind())


def _has_table(table_name: str) -> bool:
    return _inspector().has_table(table_name)


def _has_column(table_name: str, column_name: str) -> bool:
    if not _has_table(table_name):
        return False
    return any(column["name"] == column_name for column in _inspector().get_columns(table_name))


def upgrade() -> None:
    if not _has_table("task_items"):
        return

    with op.batch_alter_table("task_items") as batch_op:
        if not _has_column("task_items", "blocked"):
            batch_op.add_column(sa.Column("blocked", sa.Boolean(), nullable=False, server_default=sa.text("0")))
        if not _has_column("task_items", "blocked_reason"):
            batch_op.add_column(sa.Column("blocked_reason", sa.Text(), nullable=True))
        if not _has_column("task_items", "completed_at"):
            batch_op.add_column(sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True))
        if not _has_column("task_items", "escalated"):
            batch_op.add_column(sa.Column("escalated", sa.Boolean(), nullable=False, server_default=sa.text("0")))
        if not _has_column("task_items", "escalation_level"):
            batch_op.add_column(sa.Column("escalation_level", sa.String(length=30), nullable=True))
        if not _has_column("task_items", "dependencies_json"):
            batch_op.add_column(sa.Column("dependencies_json", sa.Text(), nullable=False, server_default="[]"))
        if not _has_column("task_items", "activity_log_json"):
            batch_op.add_column(sa.Column("activity_log_json", sa.Text(), nullable=False, server_default="[]"))


def downgrade() -> None:
    if not _has_table("task_items"):
        return

    with op.batch_alter_table("task_items") as batch_op:
        if _has_column("task_items", "activity_log_json"):
            batch_op.drop_column("activity_log_json")
        if _has_column("task_items", "dependencies_json"):
            batch_op.drop_column("dependencies_json")
        if _has_column("task_items", "escalation_level"):
            batch_op.drop_column("escalation_level")
        if _has_column("task_items", "escalated"):
            batch_op.drop_column("escalated")
        if _has_column("task_items", "completed_at"):
            batch_op.drop_column("completed_at")
        if _has_column("task_items", "blocked_reason"):
            batch_op.drop_column("blocked_reason")
        if _has_column("task_items", "blocked"):
            batch_op.drop_column("blocked")
