"""Scope offline expense idempotency identifiers to each account."""

from alembic import op
import sqlalchemy as sa


revision = "0007_scope_expense_client_ids"
down_revision = "0006_stock_tax_holding_period"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    unique_constraints = inspector.get_unique_constraints("expenses")
    old_constraint = next((item for item in unique_constraints if item.get("column_names") == ["client_tx_id"]), None)
    new_exists = any(item.get("column_names") == ["user_id", "client_tx_id"] for item in unique_constraints)
    if not old_constraint and new_exists:
        return
    if bind.dialect.name == "sqlite":
        naming = {"uq": "uq_%(table_name)s_%(column_0_name)s"}
        with op.batch_alter_table("expenses", naming_convention=naming) as batch:
            if old_constraint:
                batch.drop_constraint(old_constraint.get("name") or "uq_expenses_client_tx_id", type_="unique")
            if not new_exists:
                batch.create_unique_constraint("uq_expense_user_client_tx", ["user_id", "client_tx_id"])
    else:
        if old_constraint and old_constraint.get("name"):
            op.drop_constraint(old_constraint["name"], "expenses", type_="unique")
        if not new_exists:
            op.create_unique_constraint("uq_expense_user_client_tx", "expenses", ["user_id", "client_tx_id"])


def downgrade() -> None:
    op.drop_constraint("uq_expense_user_client_tx", "expenses", type_="unique")
    op.create_unique_constraint("uq_expenses_client_tx_id", "expenses", ["client_tx_id"])
