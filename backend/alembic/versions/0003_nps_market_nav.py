"""Add daily NAV tracking fields for NPS accounts."""

from alembic import op
import sqlalchemy as sa


revision = "0003_nps_market_nav"
down_revision = "0002_expense_options"
branch_labels = None
depends_on = None


def upgrade() -> None:
    existing = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("nps_accounts")}
    for name, column_type in (
        ("nps_scheme_code", sa.String(length=20)),
        ("nps_units", sa.Numeric(18, 4)),
        ("current_nav", sa.Numeric(18, 4)),
        ("last_nav_updated_at", sa.DateTime(timezone=True)),
    ):
        if name not in existing:
            op.add_column("nps_accounts", sa.Column(name, column_type, nullable=True))
    for table, name in (("stock_holdings", "market_price_date"), ("mutual_funds", "nav_date"), ("nps_accounts", "nav_date")):
        columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table)}
        if name not in columns:
            op.add_column(table, sa.Column(name, sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("nps_accounts", "nav_date")
    op.drop_column("mutual_funds", "nav_date")
    op.drop_column("stock_holdings", "market_price_date")
    op.drop_column("nps_accounts", "last_nav_updated_at")
    op.drop_column("nps_accounts", "current_nav")
    op.drop_column("nps_accounts", "nps_units")
    op.drop_column("nps_accounts", "nps_scheme_code")
