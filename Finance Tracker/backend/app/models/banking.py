from datetime import date, datetime
from decimal import Decimal
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import IDMixin, SoftArchiveMixin, TimestampMixin


class BankAccount(Base, IDMixin, TimestampMixin, SoftArchiveMixin):
    __tablename__ = "bank_accounts"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    bank_name: Mapped[str] = mapped_column(String(120), nullable=False)
    account_nickname: Mapped[str] = mapped_column(String(120), nullable=False)
    account_type: Mapped[str] = mapped_column(String(40), nullable=False)  # savings, salary, current, liquid
    opening_balance: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    current_balance: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    total_credits: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    total_debits: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    interest_received: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    is_emergency_accessible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AccountTransaction(Base, IDMixin, TimestampMixin):
    """Central ledger linking every financial event to prevent double-counting."""
    __tablename__ = "account_transactions"
    __table_args__ = (
        Index("ix_acct_tx_user_date", "user_id", "transaction_date"),
        Index("ix_acct_tx_ref", "reference_type", "reference_id"),
    )

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    bank_account_id: Mapped[int | None] = mapped_column(ForeignKey("bank_accounts.id", ondelete="RESTRICT"), nullable=True, index=True)
    credit_card_id: Mapped[int | None] = mapped_column(ForeignKey("credit_cards.id", ondelete="RESTRICT"), nullable=True, index=True)
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False)
    direction: Mapped[str] = mapped_column(String(10), nullable=False)  # credit, debit
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    category_tag: Mapped[str] = mapped_column(String(60), nullable=False)
    # e.g., expense, income, stock_purchase, stock_sale, cc_bill_payment, bond_interest, bond_principal, loan_emi, transfer, adjustment
    reference_type: Mapped[str] = mapped_column(String(60), nullable=False)
    reference_id: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str] = mapped_column(String(300), nullable=False)
    client_tx_id: Mapped[str | None] = mapped_column(String(100), unique=True, nullable=True)
    balance_after: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)


class AccountBalanceAdjustment(Base, IDMixin, TimestampMixin):
    __tablename__ = "account_balance_adjustments"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    bank_account_id: Mapped[int] = mapped_column(ForeignKey("bank_accounts.id", ondelete="RESTRICT"), nullable=False, index=True)
    adjustment_date: Mapped[date] = mapped_column(Date, nullable=False)
    previous_balance: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    new_balance: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    delta: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    reason: Mapped[str] = mapped_column(String(300), nullable=False)


class Income(Base, IDMixin, TimestampMixin, SoftArchiveMixin):
    __tablename__ = "income"
    __table_args__ = (Index("ix_income_user_date", "user_id", "income_date"),)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    income_type: Mapped[str] = mapped_column(String(60), nullable=False)
    # salary, bank_interest, stock_dividend, bond_interest, fd_interest, rd_interest, other
    source: Mapped[str] = mapped_column(String(150), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    tds: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    income_date: Mapped[date] = mapped_column(Date, nullable=False)
    financial_year: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), default="received", nullable=False)  # expected, received
    bank_account_id: Mapped[int | None] = mapped_column(ForeignKey("bank_accounts.id", ondelete="RESTRICT"), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    reference_type: Mapped[str | None] = mapped_column(String(60), nullable=True)
    reference_id: Mapped[int | None] = mapped_column(Integer, nullable=True)


class MonthlySummary(Base, IDMixin, TimestampMixin):
    """Module 3: Manual monthly entries. Strictly no calculated savings/balance fields."""
    __tablename__ = "monthly_summaries"
    __table_args__ = (UniqueConstraint("user_id", "month_key", name="uq_monthly_summary_user_month"),)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    month_key: Mapped[str] = mapped_column(String(7), nullable=False)  # YYYY-MM
    financial_year: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    salary: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    total_expenses: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    additional_income: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

