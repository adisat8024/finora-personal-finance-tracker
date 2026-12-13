"""Track credit card reward modes and cashback redemptions."""

from alembic import op
import sqlalchemy as sa


revision = "0005_credit_card_reward_modes"
down_revision = "0004_asset_specific_investments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    card_columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("credit_cards")}
    if "reward_mode" not in card_columns:
        op.add_column("credit_cards", sa.Column("reward_mode", sa.String(length=20), nullable=False, server_default="points"))
    if "cashback_earned" not in card_columns:
        op.add_column("credit_cards", sa.Column("cashback_earned", sa.Numeric(18, 2), nullable=False, server_default="0.00"))
    log_columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("reward_point_logs")}
    if "redemption_kind" not in log_columns:
        op.add_column("reward_point_logs", sa.Column("redemption_kind", sa.String(length=20), nullable=True))
    if "cashback_amount" not in log_columns:
        op.add_column("reward_point_logs", sa.Column("cashback_amount", sa.Numeric(18, 2), nullable=True))


def downgrade() -> None:
    op.drop_column("reward_point_logs", "cashback_amount")
    op.drop_column("reward_point_logs", "redemption_kind")
    op.drop_column("credit_cards", "cashback_earned")
    op.drop_column("credit_cards", "reward_mode")
