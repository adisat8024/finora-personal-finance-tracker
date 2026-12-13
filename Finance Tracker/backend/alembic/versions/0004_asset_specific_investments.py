"""Store asset-specific fields for PPF, ETFs, and gold."""

from alembic import op
import sqlalchemy as sa


revision = "0004_asset_specific_investments"
down_revision = "0003_nps_market_nav"
branch_labels = None
depends_on = None


def upgrade() -> None:
    existing = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("investments")}
    columns = (
        ("symbol", sa.String(length=30)),
        ("units", sa.Numeric(18, 4)),
        ("unit_price", sa.Numeric(18, 4)),
        ("interest_rate", sa.Numeric(8, 4)),
        ("gold_karat", sa.Integer()),
        ("price_date", sa.Date()),
    )
    for name, column_type in columns:
        if name not in existing:
            op.add_column("investments", sa.Column(name, column_type, nullable=True))
    indexes = {index["name"] for index in sa.inspect(op.get_bind()).get_indexes("investments")}
    if "ix_investments_symbol" not in indexes:
        op.create_index("ix_investments_symbol", "investments", ["symbol"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_investments_symbol", table_name="investments")
    for name in ("price_date", "gold_karat", "interest_rate", "unit_price", "units", "symbol"):
        op.drop_column("investments", name)
