from datetime import date
from decimal import Decimal
from sqlalchemy import Boolean, Date, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import IDMixin, SoftArchiveMixin, TimestampMixin


class ExpenseCategory(Base, IDMixin, TimestampMixin):
    __tablename__ = "expense_categories"

    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    subcategory: Mapped[str | None] = mapped_column(String(80), nullable=True)
    is_custom: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class ExpenseOption(Base, IDMixin, TimestampMixin):
    __tablename__ = "expense_options"
    __table_args__ = (
        UniqueConstraint("user_id", "option_type", "parent_value", "value", name="uq_expense_option_user_type_parent_value"),
    )

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    option_type: Mapped[str] = mapped_column(String(30), nullable=False)  # expense_type, category, payment_method
    value: Mapped[str] = mapped_column(String(80), nullable=False)
    parent_value: Mapped[str] = mapped_column(String(60), default="", server_default="", nullable=False)  # Expense type for categories


class Friend(Base, IDMixin, TimestampMixin):
    __tablename__ = "friends"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    contact: Mapped[str | None] = mapped_column(String(100), nullable=True)


class Expense(Base, IDMixin, TimestampMixin, SoftArchiveMixin):
    __tablename__ = "expenses"
    __table_args__ = (
        Index("ix_expense_user_date", "user_id", "transaction_date"),
        UniqueConstraint("user_id", "client_tx_id", name="uq_expense_user_client_tx"),
    )

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False)
    financial_year: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    total_amount_paid: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    description: Mapped[str] = mapped_column(String(300), nullable=False)
    expense_type: Mapped[str] = mapped_column(String(60), nullable=False)  # Food, Travel, Shopping, etc.
    category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    subcategory: Mapped[str | None] = mapped_column(String(80), nullable=True)
    payment_method: Mapped[str] = mapped_column(String(40), nullable=False)  # upi, bank_transfer, debit_card, credit_card, cash, lazypay, amazon_pay_wallet
    bank_account_id: Mapped[int | None] = mapped_column(ForeignKey("bank_accounts.id", ondelete="RESTRICT"), nullable=True)
    credit_card_id: Mapped[int | None] = mapped_column(ForeignKey("credit_cards.id", ondelete="RESTRICT"), nullable=True)
    amount_spent_for_friends: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    personal_expense: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    amount_recoverable: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    amount_recovered: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    client_tx_id: Mapped[str | None] = mapped_column(String(100), nullable=True)


class ExpenseSplit(Base, IDMixin, TimestampMixin):
    __tablename__ = "expense_splits"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    expense_id: Mapped[int] = mapped_column(ForeignKey("expenses.id", ondelete="CASCADE"), nullable=False, index=True)
    friend_id: Mapped[int] = mapped_column(ForeignKey("friends.id", ondelete="RESTRICT"), nullable=False, index=True)
    share_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    recovered_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    settled_at: Mapped[date | None] = mapped_column(Date, nullable=True)


class Budget(Base, IDMixin, TimestampMixin):
    __tablename__ = "budgets"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    month_key: Mapped[str] = mapped_column(String(7), nullable=False, index=True)  # YYYY-MM
    category: Mapped[str] = mapped_column(String(80), nullable=False)  # "ALL" for overall monthly budget
    planned_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    period_end: Mapped[date | None] = mapped_column(Date, nullable=True)


class RecurringTransaction(Base, IDMixin, TimestampMixin, SoftArchiveMixin):
    __tablename__ = "recurring_transactions"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    tx_kind: Mapped[str] = mapped_column(String(40), nullable=False)  # sip, rd, nps, emi, rent, subscription, utility
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    frequency: Mapped[str] = mapped_column(String(20), nullable=False)  # daily, weekly, monthly, quarterly, yearly
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    next_due_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    bank_account_id: Mapped[int | None] = mapped_column(ForeignKey("bank_accounts.id", ondelete="RESTRICT"), nullable=True)
    credit_card_id: Mapped[int | None] = mapped_column(ForeignKey("credit_cards.id", ondelete="RESTRICT"), nullable=True)
    last_confirmed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_paused: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

