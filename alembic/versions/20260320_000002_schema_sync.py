from alembic import op  # type: ignore[attr-defined]
import sqlalchemy as sa

revision = "20260320_000002"
down_revision = "20260320_000001"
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


def _has_index(table_name: str, index_name: str) -> bool:
    if not _has_table(table_name):
        return False
    return any(index["name"] == index_name for index in _inspector().get_indexes(table_name))


def _create_index_if_missing(name: str, table_name: str, columns: list[str], *, unique: bool = False) -> None:
    if not _has_index(table_name, name):
        op.create_index(name, table_name, columns, unique=unique)


def upgrade() -> None:
    if _has_table("knowledge_chunks") and not _has_column("knowledge_chunks", "embedding_json"):
        with op.batch_alter_table("knowledge_chunks") as batch_op:
            batch_op.add_column(sa.Column("embedding_json", sa.Text(), nullable=True))

    if not _has_table("recommendations"):
        op.create_table(
            "recommendations",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("run_id", sa.Integer(), sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("category", sa.String(length=80), nullable=False),
            sa.Column("owner", sa.String(length=50), nullable=False),
            sa.Column("priority", sa.String(length=20), nullable=False),
            sa.Column("rank", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(length=30), nullable=False),
            sa.Column("problem_statement", sa.Text(), nullable=False),
            sa.Column("impact", sa.Text(), nullable=False),
            sa.Column("recommendation_text", sa.Text(), nullable=False),
            sa.Column("business_impact", sa.Text(), nullable=False),
            sa.Column("technical_impact", sa.Text(), nullable=False),
            sa.Column("effort", sa.String(length=20), nullable=False),
            sa.Column("feasibility", sa.Float(), nullable=False),
            sa.Column("total_score", sa.Float(), nullable=False),
            sa.Column("evidence_json", sa.Text(), nullable=False),
            sa.Column("score_breakdown_json", sa.Text(), nullable=False),
            sa.Column("citations_json", sa.Text(), nullable=False),
        )
    _create_index_if_missing("ix_recommendations_id", "recommendations", ["id"])

    if not _has_table("requirements"):
        op.create_table(
            "requirements",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("run_id", sa.Integer(), sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False),
            sa.Column("recommendation_id", sa.Integer(), sa.ForeignKey("recommendations.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("type", sa.String(length=80), nullable=False),
            sa.Column("status", sa.String(length=30), nullable=False),
            sa.Column("problem_statement", sa.Text(), nullable=False),
            sa.Column("impact", sa.Text(), nullable=False),
            sa.Column("business_impact", sa.Text(), nullable=False),
            sa.Column("technical_impact", sa.Text(), nullable=False),
            sa.Column("proposed_requirement", sa.Text(), nullable=False),
            sa.Column("priority", sa.String(length=20), nullable=False),
            sa.Column("effort", sa.String(length=20), nullable=False),
            sa.Column("feasibility", sa.Float(), nullable=False),
            sa.Column("kpi_success_metric", sa.Text(), nullable=False),
            sa.Column("owner_suggestion", sa.String(length=50), nullable=False),
            sa.Column("evidence_json", sa.Text(), nullable=False),
            sa.Column("affected_entities_json", sa.Text(), nullable=False),
            sa.Column("dependencies_json", sa.Text(), nullable=False),
            sa.Column("risks_json", sa.Text(), nullable=False),
            sa.Column("implementation_notes", sa.Text(), nullable=False),
        )
    _create_index_if_missing("ix_requirements_id", "requirements", ["id"])

    if not _has_table("initiatives"):
        op.create_table(
            "initiatives",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("run_id", sa.Integer(), sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False),
            sa.Column("recommendation_id", sa.Integer(), sa.ForeignKey("recommendations.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("summary", sa.Text(), nullable=False),
            sa.Column("owner_role", sa.String(length=50), nullable=False),
            sa.Column("priority", sa.String(length=20), nullable=False),
            sa.Column("status", sa.String(length=30), nullable=False),
            sa.Column("execution_notes", sa.Text(), nullable=False),
            sa.Column("approved_by", sa.String(length=120), nullable=True),
            sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("executed_by", sa.String(length=120), nullable=True),
            sa.Column("executed_at", sa.DateTime(timezone=True), nullable=True),
        )
    _create_index_if_missing("ix_initiatives_id", "initiatives", ["id"])

    if not _has_table("outcomes"):
        op.create_table(
            "outcomes",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("initiative_id", sa.Integer(), sa.ForeignKey("initiatives.id", ondelete="CASCADE"), nullable=False),
            sa.Column("run_id", sa.Integer(), sa.ForeignKey("analysis_runs.id", ondelete="SET NULL"), nullable=True),
            sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("metric_name", sa.String(length=120), nullable=False),
            sa.Column("baseline_value", sa.Float(), nullable=True),
            sa.Column("current_value", sa.Float(), nullable=True),
            sa.Column("target_value", sa.Float(), nullable=True),
            sa.Column("unit", sa.String(length=40), nullable=True),
            sa.Column("status", sa.String(length=30), nullable=False),
            sa.Column("notes", sa.Text(), nullable=False),
        )
    _create_index_if_missing("ix_outcomes_id", "outcomes", ["id"])

    if not _has_table("innovation_opportunities"):
        op.create_table(
            "innovation_opportunities",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("run_id", sa.Integer(), sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("status", sa.String(length=30), nullable=False),
            sa.Column("priority", sa.String(length=20), nullable=False),
            sa.Column("confidence_score", sa.Float(), nullable=False),
            sa.Column("summary", sa.Text(), nullable=False),
            sa.Column("evidence_json", sa.Text(), nullable=False),
            sa.Column("validation_plan", sa.Text(), nullable=False),
            sa.Column("recommendation", sa.Text(), nullable=False),
            sa.Column("cluster_id", sa.String(length=80), nullable=True),
            sa.Column("signal_ids_json", sa.Text(), nullable=False, server_default="[]"),
        )
    else:
        if not _has_column("innovation_opportunities", "cluster_id"):
            with op.batch_alter_table("innovation_opportunities") as batch_op:
                batch_op.add_column(sa.Column("cluster_id", sa.String(length=80), nullable=True))
        if not _has_column("innovation_opportunities", "signal_ids_json"):
            with op.batch_alter_table("innovation_opportunities") as batch_op:
                batch_op.add_column(sa.Column("signal_ids_json", sa.Text(), nullable=False, server_default="[]"))
    _create_index_if_missing("ix_innovation_opportunities_id", "innovation_opportunities", ["id"])

    if not _has_table("connector_states"):
        op.create_table(
            "connector_states",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("name", sa.String(length=80), nullable=False),
            sa.Column("display_name", sa.String(length=120), nullable=False),
            sa.Column("source_type", sa.String(length=80), nullable=False),
            sa.Column("status", sa.String(length=30), nullable=False),
            sa.Column("schedule_interval_minutes", sa.Integer(), nullable=False),
            sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_error", sa.Text(), nullable=True),
            sa.Column("config_json", sa.Text(), nullable=False),
            sa.Column("reliability_score", sa.Float(), nullable=False, server_default="1.0"),
            sa.UniqueConstraint("name", name="uq_connector_states_name"),
        )
    elif not _has_column("connector_states", "reliability_score"):
        with op.batch_alter_table("connector_states") as batch_op:
            batch_op.add_column(sa.Column("reliability_score", sa.Float(), nullable=False, server_default="1.0"))
    _create_index_if_missing("ix_connector_states_id", "connector_states", ["id"])

    if not _has_table("market_signals"):
        op.create_table(
            "market_signals",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("source_type", sa.String(length=80), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("summary", sa.Text(), nullable=False),
            sa.Column("impact_level", sa.String(length=20), nullable=False),
            sa.Column("metadata_json", sa.Text(), nullable=False),
        )
    _create_index_if_missing("ix_market_signals_id", "market_signals", ["id"])

    if not _has_table("ingested_signals"):
        op.create_table(
            "ingested_signals",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("connector_name", sa.String(length=80), nullable=False),
            sa.Column("signal_type", sa.String(length=80), nullable=False),
            sa.Column("domain", sa.String(length=50), nullable=False),
            sa.Column("source_type", sa.String(length=80), nullable=False),
            sa.Column("entity_ref", sa.String(length=255), nullable=True),
            sa.Column("severity", sa.String(length=20), nullable=False),
            sa.Column("signal_timestamp", sa.DateTime(timezone=True), nullable=True),
            sa.Column("summary", sa.Text(), nullable=False),
            sa.Column("raw_metadata_json", sa.Text(), nullable=False),
        )
    _create_index_if_missing("ix_ingested_signals_id", "ingested_signals", ["id"])
    _create_index_if_missing("ix_ingested_signals_connector_name", "ingested_signals", ["connector_name"])

    if not _has_table("users"):
        op.create_table(
            "users",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("username", sa.String(length=120), nullable=False),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("hashed_password", sa.String(length=255), nullable=False),
            sa.Column("role", sa.String(length=50), nullable=False),
            sa.Column("is_active", sa.Boolean(), nullable=False),
            sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint("email", name="uq_users_email"),
        )
    _create_index_if_missing("ix_users_id", "users", ["id"])
    _create_index_if_missing("ix_users_username", "users", ["username"], unique=True)

    if not _has_table("outcome_feedback"):
        op.create_table(
            "outcome_feedback",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("recommendation_id", sa.Integer(), sa.ForeignKey("recommendations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("initiative_id", sa.Integer(), sa.ForeignKey("initiatives.id", ondelete="SET NULL"), nullable=True),
            sa.Column("run_id", sa.Integer(), sa.ForeignKey("analysis_runs.id", ondelete="SET NULL"), nullable=True),
            sa.Column("outcome_quality", sa.Float(), nullable=False),
            sa.Column("kpi_achieved", sa.Boolean(), nullable=True),
            sa.Column("actual_effort", sa.String(length=20), nullable=True),
            sa.Column("notes", sa.Text(), nullable=False),
            sa.Column("recorded_by", sa.String(length=120), nullable=False),
        )
    _create_index_if_missing("ix_outcome_feedback_id", "outcome_feedback", ["id"])
    _create_index_if_missing("ix_outcome_feedback_recommendation_id", "outcome_feedback", ["recommendation_id"])

    if not _has_table("user_sessions"):
        op.create_table(
            "user_sessions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("token_hash", sa.String(length=255), nullable=False),
            sa.Column("token_type", sa.String(length=20), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("revoked", sa.Boolean(), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        )
    _create_index_if_missing("ix_user_sessions_id", "user_sessions", ["id"])
    _create_index_if_missing("ix_user_sessions_user_id", "user_sessions", ["user_id"])
    _create_index_if_missing("ix_user_sessions_token_hash", "user_sessions", ["token_hash"], unique=True)

    if not _has_table("learning_weights"):
        op.create_table(
            "learning_weights",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("category", sa.String(length=80), nullable=False),
            sa.Column("strategy_profile", sa.String(length=40), nullable=False),
            sa.Column("avg_outcome_quality", sa.Float(), nullable=False),
            sa.Column("sample_count", sa.Integer(), nullable=False),
            sa.Column("multiplier", sa.Float(), nullable=False),
        )
    _create_index_if_missing("ix_learning_weights_id", "learning_weights", ["id"])

    if not _has_table("teams"):
        op.create_table(
            "teams",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("function", sa.String(length=80), nullable=False),
            sa.Column("manager_name", sa.String(length=120), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False),
            sa.UniqueConstraint("name", name="uq_teams_name"),
        )
    _create_index_if_missing("ix_teams_id", "teams", ["id"])

    if not _has_table("team_members"):
        op.create_table(
            "team_members",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("team_id", sa.Integer(), sa.ForeignKey("teams.id", ondelete="CASCADE"), nullable=False),
            sa.Column("actor_name", sa.String(length=120), nullable=False),
            sa.Column("role", sa.String(length=50), nullable=False),
            sa.Column("capacity_pct", sa.Float(), nullable=False),
        )
    _create_index_if_missing("ix_team_members_id", "team_members", ["id"])
    _create_index_if_missing("ix_team_members_team_id", "team_members", ["team_id"])

    if not _has_table("ownership_maps"):
        op.create_table(
            "ownership_maps",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("entity_type", sa.String(length=80), nullable=False),
            sa.Column("entity_ref", sa.String(length=255), nullable=False),
            sa.Column("team_id", sa.Integer(), sa.ForeignKey("teams.id", ondelete="SET NULL"), nullable=True),
            sa.Column("owner_name", sa.String(length=120), nullable=False),
            sa.Column("owner_role", sa.String(length=50), nullable=False),
        )
    _create_index_if_missing("ix_ownership_maps_id", "ownership_maps", ["id"])
    _create_index_if_missing("ix_ownership_maps_entity_ref", "ownership_maps", ["entity_ref"])

    if not _has_table("workflow_rules"):
        op.create_table(
            "workflow_rules",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("trigger_type", sa.String(length=80), nullable=False),
            sa.Column("condition_json", sa.Text(), nullable=False),
            sa.Column("action_json", sa.Text(), nullable=False),
            sa.Column("enabled", sa.Boolean(), nullable=False),
            sa.UniqueConstraint("name", name="uq_workflow_rules_name"),
        )
    _create_index_if_missing("ix_workflow_rules_id", "workflow_rules", ["id"])

    if not _has_table("task_items"):
        op.create_table(
            "task_items",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("status", sa.String(length=30), nullable=False),
            sa.Column("priority", sa.String(length=20), nullable=False),
            sa.Column("assigned_team_id", sa.Integer(), sa.ForeignKey("teams.id", ondelete="SET NULL"), nullable=True),
            sa.Column("assigned_owner", sa.String(length=120), nullable=True),
            sa.Column("initiative_id", sa.Integer(), sa.ForeignKey("initiatives.id", ondelete="SET NULL"), nullable=True),
            sa.Column("run_id", sa.Integer(), sa.ForeignKey("analysis_runs.id", ondelete="SET NULL"), nullable=True),
            sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        )
    _create_index_if_missing("ix_task_items_id", "task_items", ["id"])
    _create_index_if_missing("ix_task_items_initiative_id", "task_items", ["initiative_id"])
    _create_index_if_missing("ix_task_items_run_id", "task_items", ["run_id"])

    if not _has_table("kpi_mappings"):
        op.create_table(
            "kpi_mappings",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("kpi_name", sa.String(length=120), nullable=False),
            sa.Column("domain", sa.String(length=50), nullable=False),
            sa.Column("initiative_id", sa.Integer(), sa.ForeignKey("initiatives.id", ondelete="SET NULL"), nullable=True),
            sa.Column("owner_role", sa.String(length=50), nullable=False),
            sa.Column("target_value", sa.Float(), nullable=True),
            sa.Column("unit", sa.String(length=40), nullable=True),
        )
    _create_index_if_missing("ix_kpi_mappings_id", "kpi_mappings", ["id"])
    _create_index_if_missing("ix_kpi_mappings_initiative_id", "kpi_mappings", ["initiative_id"])


def downgrade() -> None:
    if _has_table("kpi_mappings"):
        for index_name in ["ix_kpi_mappings_initiative_id", "ix_kpi_mappings_id"]:
            if _has_index("kpi_mappings", index_name):
                op.drop_index(index_name, table_name="kpi_mappings")
        op.drop_table("kpi_mappings")

    if _has_table("task_items"):
        for index_name in ["ix_task_items_run_id", "ix_task_items_initiative_id", "ix_task_items_id"]:
            if _has_index("task_items", index_name):
                op.drop_index(index_name, table_name="task_items")
        op.drop_table("task_items")

    if _has_table("workflow_rules"):
        if _has_index("workflow_rules", "ix_workflow_rules_id"):
            op.drop_index("ix_workflow_rules_id", table_name="workflow_rules")
        op.drop_table("workflow_rules")

    if _has_table("ownership_maps"):
        for index_name in ["ix_ownership_maps_entity_ref", "ix_ownership_maps_id"]:
            if _has_index("ownership_maps", index_name):
                op.drop_index(index_name, table_name="ownership_maps")
        op.drop_table("ownership_maps")

    if _has_table("team_members"):
        for index_name in ["ix_team_members_team_id", "ix_team_members_id"]:
            if _has_index("team_members", index_name):
                op.drop_index(index_name, table_name="team_members")
        op.drop_table("team_members")

    if _has_table("teams"):
        if _has_index("teams", "ix_teams_id"):
            op.drop_index("ix_teams_id", table_name="teams")
        op.drop_table("teams")

    if _has_table("learning_weights"):
        if _has_index("learning_weights", "ix_learning_weights_id"):
            op.drop_index("ix_learning_weights_id", table_name="learning_weights")
        op.drop_table("learning_weights")

    if _has_table("user_sessions"):
        for index_name in ["ix_user_sessions_token_hash", "ix_user_sessions_user_id", "ix_user_sessions_id"]:
            if _has_index("user_sessions", index_name):
                op.drop_index(index_name, table_name="user_sessions")
        op.drop_table("user_sessions")

    if _has_table("outcome_feedback"):
        for index_name in ["ix_outcome_feedback_recommendation_id", "ix_outcome_feedback_id"]:
            if _has_index("outcome_feedback", index_name):
                op.drop_index(index_name, table_name="outcome_feedback")
        op.drop_table("outcome_feedback")

    if _has_table("users"):
        for index_name in ["ix_users_username", "ix_users_id"]:
            if _has_index("users", index_name):
                op.drop_index(index_name, table_name="users")
        op.drop_table("users")

    if _has_table("ingested_signals"):
        for index_name in ["ix_ingested_signals_connector_name", "ix_ingested_signals_id"]:
            if _has_index("ingested_signals", index_name):
                op.drop_index(index_name, table_name="ingested_signals")
        op.drop_table("ingested_signals")

    if _has_table("market_signals"):
        if _has_index("market_signals", "ix_market_signals_id"):
            op.drop_index("ix_market_signals_id", table_name="market_signals")
        op.drop_table("market_signals")

    if _has_table("connector_states"):
        if _has_index("connector_states", "ix_connector_states_id"):
            op.drop_index("ix_connector_states_id", table_name="connector_states")
        op.drop_table("connector_states")

    if _has_table("innovation_opportunities"):
        if _has_index("innovation_opportunities", "ix_innovation_opportunities_id"):
            op.drop_index("ix_innovation_opportunities_id", table_name="innovation_opportunities")
        op.drop_table("innovation_opportunities")

    if _has_table("outcomes"):
        if _has_index("outcomes", "ix_outcomes_id"):
            op.drop_index("ix_outcomes_id", table_name="outcomes")
        op.drop_table("outcomes")

    if _has_table("initiatives"):
        if _has_index("initiatives", "ix_initiatives_id"):
            op.drop_index("ix_initiatives_id", table_name="initiatives")
        op.drop_table("initiatives")

    if _has_table("requirements"):
        if _has_index("requirements", "ix_requirements_id"):
            op.drop_index("ix_requirements_id", table_name="requirements")
        op.drop_table("requirements")

    if _has_table("recommendations"):
        if _has_index("recommendations", "ix_recommendations_id"):
            op.drop_index("ix_recommendations_id", table_name="recommendations")
        op.drop_table("recommendations")

    if _has_table("knowledge_chunks") and _has_column("knowledge_chunks", "embedding_json"):
        with op.batch_alter_table("knowledge_chunks") as batch_op:
            batch_op.drop_column("embedding_json")
