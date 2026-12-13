"""Add per-user expense type, category, and payment method options."""

import sqlalchemy as sa
from alembic import op


revision = "0002_expense_options"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The initial migration creates the current metadata on a brand-new DB.
    # Existing databases stamped at 0001 need this table created here.
    if not sa.inspect(op.get_bind()).has_table("expense_options"):
        op.create_table(
            "expense_options",
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("option_type", sa.String(length=30), nullable=False),
            sa.Column("value", sa.String(length=80), nullable=False),
            sa.Column("parent_value", sa.String(length=60), server_default="", nullable=False),
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "user_id",
                "option_type",
                "parent_value",
                "value",
                name="uq_expense_option_user_type_parent_value",
            ),
        )
        op.create_index("ix_expense_options_id", "expense_options", ["id"])
        op.create_index("ix_expense_options_user_id", "expense_options", ["user_id"])


def downgrade() -> None:
    if sa.inspect(op.get_bind()).has_table("expense_options"):
        op.drop_table("expense_options")
