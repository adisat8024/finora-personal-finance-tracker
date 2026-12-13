from datetime import date
from decimal import Decimal
from sqlalchemy import Boolean, Date, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import IDMixin, SoftArchiveMixin, TimestampMixin


class SharedCreditLimit(Base, IDMixin, TimestampMixin):
    __tablename__ = "shared_credit_limits"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    group_name: Mapped[str] = mapped_column(String(120), nullable=False)  # e.g. "HDFC Shared Pool"
    total_limit: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)


class CreditCard(Base, IDMixin, TimestampMixin, SoftArchiveMixin):
    __tablename__ = "credit_cards"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    bank_name: Mapped[str] = mapped_column(String(120), nullable=False)
    card_name: Mapped[str] = mapped_column(String(120), nullable=False)
    last_four_digits: Mapped[str] = mapped_column(String(4), nullable=False)
    credit_limit: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    shared_limit_id: Mapped[int | None] = mapped_column(ForeignKey("shared_credit_limits.id", ondelete="SET NULL"), nullable=True, index=True)
    outstanding_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    billing_cycle_day: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    statement_day: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    due_day: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    reward_points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    expiring_points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reward_mode: Mapped[str] = mapped_column(String(20), default="points", nullable=False)  # points, cashback
    cashback_earned: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)


class CreditCardStatement(Base, IDMixin, TimestampMixin):
    __tablename__ = "credit_card_statements"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    credit_card_id: Mapped[int] = mapped_column(ForeignKey("credit_cards.id", ondelete="CASCADE"), nullable=False, index=True)
    statement_date: Mapped[date] = mapped_column(Date, nullable=False)
    payment_due_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    statement_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    minimum_amount_due: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    total_amount_due: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    amount_paid: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    payment_status: Mapped[str] = mapped_column(String(20), default="unpaid", nullable=False)  # unpaid, partial, paid, overdue


class CreditCardPayment(Base, IDMixin, TimestampMixin):
    __tablename__ = "credit_card_payments"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    credit_card_id: Mapped[int] = mapped_column(ForeignKey("credit_cards.id", ondelete="RESTRICT"), nullable=False, index=True)
    statement_id: Mapped[int | None] = mapped_column(ForeignKey("credit_card_statements.id", ondelete="SET NULL"), nullable=True)
    bank_account_id: Mapped[int] = mapped_column(ForeignKey("bank_accounts.id", ondelete="RESTRICT"), nullable=False)
    amount_paid: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    payment_date: Mapped[date] = mapped_column(Date, nullable=False)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)


class RewardPointLog(Base, IDMixin, TimestampMixin):
    __tablename__ = "reward_point_logs"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    credit_card_id: Mapped[int] = mapped_column(ForeignKey("credit_cards.id", ondelete="CASCADE"), nullable=False, index=True)
    event_date: Mapped[date] = mapped_column(Date, nullable=False)
    event_type: Mapped[str] = mapped_column(String(20), nullable=False)  # earned, redeemed, expired, cashback
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    redemption_kind: Mapped[str | None] = mapped_column(String(20), nullable=True)  # coupon, cashback, other
    cashback_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)


class Liability(Base, IDMixin, TimestampMixin, SoftArchiveMixin):
    __tablename__ = "liabilities"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    liability_name: Mapped[str] = mapped_column(String(150), nullable=False)
    liability_type: Mapped[str] = mapped_column(String(40), nullable=False)
    # no_cost_emi, regular_emi, bnpl, personal_loan, education_loan, vehicle_loan, other
    provider: Mapped[str] = mapped_column(String(120), nullable=False)
    original_purchase_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    principal: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    interest_rate: Mapped[Decimal] = mapped_column(Numeric(8, 4), default=Decimal("0.0000"), nullable=False)
    gst_total: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    processing_fee: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    total_payable: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    monthly_emi: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    total_tenure: Mapped[int] = mapped_column(Integer, nullable=False)
    completed_installments: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    payment_due_day: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    principal_paid: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    interest_paid: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    gst_paid: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    other_charges_paid: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    outstanding_principal: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    remaining_payable: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)  # active, closed, prepaid


class LoanInstallment(Base, IDMixin, TimestampMixin):
    __tablename__ = "loan_installments"
    __table_args__ = (Index("ix_installment_liability_due", "liability_id", "due_date"),)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    liability_id: Mapped[int] = mapped_column(ForeignKey("liabilities.id", ondelete="CASCADE"), nullable=False)
    installment_number: Mapped[int] = mapped_column(Integer, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    paid_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    principal_component: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    interest_component: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    gst_component: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    other_charges: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    total_paid: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    bank_account_id: Mapped[int | None] = mapped_column(ForeignKey("bank_accounts.id", ondelete="RESTRICT"), nullable=True)
    is_prepayment: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="paid", nullable=False)

