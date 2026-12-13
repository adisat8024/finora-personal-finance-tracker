"""Track realised stock gains by the holding period of matched purchase lots."""

from alembic import op
import sqlalchemy as sa


revision = "0006_stock_tax_holding_period"
down_revision = "0005_credit_card_reward_modes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    existing = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("stock_sales")}
    for name in ("short_term_realised_pnl", "long_term_realised_pnl"):
        if name not in existing:
            op.add_column("stock_sales", sa.Column(name, sa.Numeric(18, 2), nullable=False, server_default="0.00"))


def downgrade() -> None:
    op.drop_column("stock_sales", "long_term_realised_pnl")
    op.drop_column("stock_sales", "short_term_realised_pnl")
