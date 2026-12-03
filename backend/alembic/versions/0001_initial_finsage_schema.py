"""Initial FinSage AI schema (preserves existing users and transactions tables).

Revision ID: 0001_initial_finsage
Revises: None
Create Date: 2026-12-02
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision: str = "0001_initial_finsage"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    existing_tables = set(inspector.get_table_names())
    is_postgres = bind.dialect.name == "postgresql"

    if "users" not in existing_tables:
        op.create_table(
            "users",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("email", sa.String(120), nullable=False, unique=True),
            sa.Column("password_hash", sa.String(255), nullable=False),
            sa.Column("first_name", sa.String(120), nullable=False, server_default=""),
            sa.Column("last_name", sa.String(120), nullable=False, server_default=""),
            sa.Column("phone", sa.String(20), nullable=True),
            sa.Column("is_admin", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_users_email", "users", ["email"], unique=True)

    if "receipts" not in existing_tables:
        op.create_table(
            "receipts",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("filename", sa.String(255), nullable=False),
            sa.Column("file_hash", sa.String(64), nullable=False),
            sa.Column("merchant", sa.String(140), nullable=True),
            sa.Column("receipt_date", sa.Date(), nullable=True),
            sa.Column("total_amount", sa.Numeric(12, 2), nullable=True),
            sa.Column("tax_amount", sa.Numeric(12, 2), nullable=True),
            sa.Column("predicted_category", sa.String(120), nullable=True),
            sa.Column("category_confidence", sa.Float(), nullable=True),
            sa.Column("ocr_confidence", sa.Float(), nullable=False, server_default="0"),
            sa.Column("ocr_engine", sa.String(50), nullable=False, server_default="opencv"),
            sa.Column("raw_text", sa.Text(), nullable=True),
            sa.Column("line_items_json", sa.JSON(), nullable=False),
            sa.Column("status", sa.String(30), nullable=False, server_default="pending_confirmation"),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_receipts_user_id", "receipts", ["user_id"])
        op.create_index("ix_receipts_file_hash", "receipts", ["file_hash"])

    if "transactions" not in existing_tables:
        op.create_table(
            "transactions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("type", sa.String(20), nullable=False),
            sa.Column("category", sa.String(120), nullable=False),
            sa.Column("description", sa.String(255), nullable=False),
            sa.Column("merchant", sa.String(120), nullable=True),
            sa.Column("amount", sa.Numeric(12, 2), nullable=False),
            sa.Column("date", sa.Date(), nullable=False),
            sa.Column("is_recurring", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("category_confidence", sa.Float(), nullable=True),
            sa.Column("receipt_id", sa.Integer(), sa.ForeignKey("receipts.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_transactions_user_id", "transactions", ["user_id"])
        op.create_index("ix_transactions_date", "transactions", ["date"])
        op.create_index("ix_transactions_user_date", "transactions", ["user_id", "date"])
        op.create_index("ix_transactions_user_type_category", "transactions", ["user_id", "type", "category"])
    else:
        cols = {c["name"] for c in inspector.get_columns("transactions")}
        if is_postgres:
            op.execute("ALTER TABLE transactions ALTER COLUMN amount TYPE NUMERIC(12, 2) USING ROUND(amount::numeric, 2)")
        if "merchant" not in cols:
            op.add_column("transactions", sa.Column("merchant", sa.String(120), nullable=True))
        if "is_recurring" not in cols:
            op.add_column("transactions", sa.Column("is_recurring", sa.Boolean(), nullable=False, server_default=sa.false()))
        if "category_confidence" not in cols:
            op.add_column("transactions", sa.Column("category_confidence", sa.Float(), nullable=True))
        if "receipt_id" not in cols:
            op.add_column("transactions", sa.Column("receipt_id", sa.Integer(), sa.ForeignKey("receipts.id", ondelete="SET NULL"), nullable=True))
        if "updated_at" not in cols:
            op.add_column("transactions", sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()))
        existing_ix = {ix["name"] for ix in inspector.get_indexes("transactions")}
        if "ix_transactions_user_date" not in existing_ix:
            op.create_index("ix_transactions_user_date", "transactions", ["user_id", "date"])
        if "ix_transactions_user_type_category" not in existing_ix:
            op.create_index("ix_transactions_user_type_category", "transactions", ["user_id", "type", "category"])

    if "user_preferences" not in existing_tables:
        op.create_table(
            "user_preferences",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
            sa.Column("theme", sa.String(20), nullable=False, server_default="light"),
            sa.Column("currency", sa.String(10), nullable=False, server_default="INR"),
            sa.Column("monthly_savings_target_pct", sa.Numeric(5, 2), nullable=False, server_default="20.00"),
            sa.Column("email_alerts_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("anomaly_alerts_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("budget_alerts_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("subscription_alerts_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("voice_auto_play", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )

    if "budgets" not in existing_tables:
        op.create_table(
            "budgets",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("name", sa.String(120), nullable=False),
            sa.Column("category", sa.String(120), nullable=False),
            sa.Column("period_type", sa.String(20), nullable=False, server_default="monthly"),
            sa.Column("amount_limit", sa.Numeric(12, 2), nullable=False),
            sa.Column("alert_threshold_pct", sa.Integer(), nullable=False, server_default="80"),
            sa.Column("start_date", sa.Date(), nullable=True),
            sa.Column("end_date", sa.Date(), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_budgets_user_id", "budgets", ["user_id"])
        op.create_index("ix_budgets_user_period", "budgets", ["user_id", "period_type", "category"])

    if "financial_goals" not in existing_tables:
        op.create_table(
            "financial_goals",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("name", sa.String(140), nullable=False),
            sa.Column("category", sa.String(80), nullable=False, server_default="Savings"),
            sa.Column("target_amount", sa.Numeric(12, 2), nullable=False),
            sa.Column("current_amount", sa.Numeric(12, 2), nullable=False, server_default="0.00"),
            sa.Column("target_date", sa.Date(), nullable=False),
            sa.Column("priority", sa.String(20), nullable=False, server_default="medium"),
            sa.Column("status", sa.String(20), nullable=False, server_default="active"),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_financial_goals_user_id", "financial_goals", ["user_id"])

    if "goal_contributions" not in existing_tables:
        op.create_table(
            "goal_contributions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("goal_id", sa.Integer(), sa.ForeignKey("financial_goals.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("amount", sa.Numeric(12, 2), nullable=False),
            sa.Column("note", sa.String(255), nullable=True),
            sa.Column("contributed_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_goal_contributions_goal_id", "goal_contributions", ["goal_id"])

    if "financial_health_history" not in existing_tables:
        op.create_table(
            "financial_health_history",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("period_month", sa.String(7), nullable=False),
            sa.Column("score", sa.Float(), nullable=False),
            sa.Column("grade", sa.String(20), nullable=False),
            sa.Column("model_version", sa.String(40), nullable=False),
            sa.Column("data_sufficiency", sa.String(30), nullable=False, server_default="sufficient"),
            sa.Column("factors_json", sa.JSON(), nullable=False),
            sa.Column("recommendations_json", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_financial_health_history_user_id", "financial_health_history", ["user_id"])
        op.create_index("ix_financial_health_history_period_month", "financial_health_history", ["period_month"])

    if "ml_model_metadata" not in existing_tables:
        op.create_table(
            "ml_model_metadata",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("model_name", sa.String(100), nullable=False, unique=True),
            sa.Column("version", sa.String(40), nullable=False),
            sa.Column("algorithm", sa.String(120), nullable=False),
            sa.Column("purpose", sa.String(255), nullable=False),
            sa.Column("artifact_path", sa.String(255), nullable=False),
            sa.Column("training_dataset", sa.String(255), nullable=False),
            sa.Column("input_features_json", sa.JSON(), nullable=False),
            sa.Column("metrics_json", sa.JSON(), nullable=False),
            sa.Column("status", sa.String(30), nullable=False, server_default="ready"),
            sa.Column("trained_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )

    if "ml_prediction_logs" not in existing_tables:
        op.create_table(
            "ml_prediction_logs",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("model_name", sa.String(100), nullable=False),
            sa.Column("model_version", sa.String(40), nullable=False),
            sa.Column("model_used", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("prediction_summary", sa.JSON(), nullable=False),
            sa.Column("latency_ms", sa.Float(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_ml_prediction_logs_model_name", "ml_prediction_logs", ["model_name"])
        op.create_index("ix_ml_prediction_logs_created_at", "ml_prediction_logs", ["created_at"])

    if "anomaly_alerts" not in existing_tables:
        op.create_table(
            "anomaly_alerts",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("transaction_id", sa.Integer(), sa.ForeignKey("transactions.id", ondelete="SET NULL"), nullable=True),
            sa.Column("anomaly_type", sa.String(50), nullable=False),
            sa.Column("severity", sa.String(20), nullable=False),
            sa.Column("anomaly_score", sa.Float(), nullable=False),
            sa.Column("explanation", sa.Text(), nullable=False),
            sa.Column("amount", sa.Numeric(12, 2), nullable=True),
            sa.Column("category", sa.String(120), nullable=True),
            sa.Column("status", sa.String(20), nullable=False, server_default="open"),
            sa.Column("detected_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_anomaly_alerts_user_id", "anomaly_alerts", ["user_id"])

    if "recurring_payments" not in existing_tables:
        op.create_table(
            "recurring_payments",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("merchant_name", sa.String(140), nullable=False),
            sa.Column("category", sa.String(120), nullable=False),
            sa.Column("cadence", sa.String(30), nullable=False),
            sa.Column("average_amount", sa.Numeric(12, 2), nullable=False),
            sa.Column("last_amount", sa.Numeric(12, 2), nullable=False),
            sa.Column("price_change_pct", sa.Float(), nullable=False, server_default="0"),
            sa.Column("last_paid_date", sa.Date(), nullable=False),
            sa.Column("next_expected_date", sa.Date(), nullable=False),
            sa.Column("occurrence_count", sa.Integer(), nullable=False, server_default="2"),
            sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
            sa.Column("user_confirmed", sa.Boolean(), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_recurring_payments_user_id", "recurring_payments", ["user_id"])

    if "categorization_feedback" not in existing_tables:
        op.create_table(
            "categorization_feedback",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("transaction_id", sa.Integer(), sa.ForeignKey("transactions.id", ondelete="SET NULL"), nullable=True),
            sa.Column("description", sa.String(255), nullable=False),
            sa.Column("predicted_category", sa.String(120), nullable=True),
            sa.Column("corrected_category", sa.String(120), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_categorization_feedback_user_id", "categorization_feedback", ["user_id"])

    if "chat_conversations" not in existing_tables:
        op.create_table(
            "chat_conversations",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("title", sa.String(140), nullable=False, server_default="Financial Assistant Session"),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_chat_conversations_user_id", "chat_conversations", ["user_id"])

    if "chat_messages" not in existing_tables:
        op.create_table(
            "chat_messages",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("conversation_id", sa.Integer(), sa.ForeignKey("chat_conversations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("role", sa.String(20), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("intent", sa.String(60), nullable=True),
            sa.Column("context_summary", sa.JSON(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_chat_messages_conversation_id", "chat_messages", ["conversation_id"])

    if "notifications" not in existing_tables:
        op.create_table(
            "notifications",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("title", sa.String(160), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("notification_type", sa.String(40), nullable=False, server_default="info"),
            sa.Column("severity", sa.String(20), nullable=False, server_default="info"),
            sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("action_url", sa.String(120), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_notifications_user_id", "notifications", ["user_id"])


def downgrade() -> None:
    for table in [
        "notifications",
        "chat_messages",
        "chat_conversations",
        "categorization_feedback",
        "recurring_payments",
        "anomaly_alerts",
        "ml_prediction_logs",
        "ml_model_metadata",
        "financial_health_history",
        "goal_contributions",
        "financial_goals",
        "budgets",
        "user_preferences",
    ]:
        op.drop_table(table)
