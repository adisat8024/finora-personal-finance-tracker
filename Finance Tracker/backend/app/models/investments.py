from datetime import date, datetime
from decimal import Decimal
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import IDMixin, SoftArchiveMixin, TimestampMixin


class Investment(Base, IDMixin, TimestampMixin, SoftArchiveMixin):
    """Generic registry for ETFs, Gold, PPF, and Other Investments, plus summary linkage."""
    __tablename__ = "investments"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    asset_class: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    # ppf, etf, gold, other
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    invested_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    current_value: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    liquidity_tier: Mapped[str] = mapped_column(String(30), default="not_immediate", nullable=False)
    # immediate, within_two_days, not_immediate
    maturity_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Asset-specific data for PPF, exchange-traded funds, and physical gold.
    symbol: Mapped[str | None] = mapped_column(String(30), nullable=True, index=True)
    units: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    unit_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    interest_rate: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    gold_karat: Mapped[int | None] = mapped_column(Integer, nullable=True)
    price_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class StockHolding(Base, IDMixin, TimestampMixin, SoftArchiveMixin):
    __tablename__ = "stock_holdings"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    company_name: Mapped[str] = mapped_column(String(150), nullable=False)
    symbol: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    exchange: Mapped[str] = mapped_column(String(20), default="NSE", nullable=False)
    sector: Mapped[str] = mapped_column(String(80), default="General", nullable=False)
    current_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    previous_close: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    last_price_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    market_price_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class StockPurchaseLot(Base, IDMixin, TimestampMixin):
    __tablename__ = "stock_purchase_lots"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    holding_id: Mapped[int] = mapped_column(ForeignKey("stock_holdings.id", ondelete="CASCADE"), nullable=False, index=True)
    purchase_date: Mapped[date] = mapped_column(Date, nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    remaining_quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    purchase_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    brokerage_and_charges: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    total_purchase_cost: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    bank_account_id: Mapped[int | None] = mapped_column(ForeignKey("bank_accounts.id", ondelete="RESTRICT"), nullable=True)


class StockSale(Base, IDMixin, TimestampMixin):
    __tablename__ = "stock_sales"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    holding_id: Mapped[int] = mapped_column(ForeignKey("stock_holdings.id", ondelete="CASCADE"), nullable=False, index=True)
    selling_date: Mapped[date] = mapped_column(Date, nullable=False)
    quantity_sold: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    selling_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    transaction_charges: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    cost_basis: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    realised_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    short_term_realised_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    long_term_realised_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    holding_days_avg: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_ltcg: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    bank_account_id: Mapped[int | None] = mapped_column(ForeignKey("bank_accounts.id", ondelete="RESTRICT"), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)


class CorporateAction(Base, IDMixin, TimestampMixin):
    __tablename__ = "corporate_actions"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    holding_id: Mapped[int] = mapped_column(ForeignKey("stock_holdings.id", ondelete="CASCADE"), nullable=False, index=True)
    action_type: Mapped[str] = mapped_column(String(30), nullable=False)  # dividend, split, bonus, rights
    action_date: Mapped[date] = mapped_column(Date, nullable=False)
    ratio_or_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class StockWatchlist(Base, IDMixin, TimestampMixin):
    __tablename__ = "stock_watchlist"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(30), nullable=False)
    company_name: Mapped[str] = mapped_column(String(150), nullable=False)
    target_alert_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)


class MutualFund(Base, IDMixin, TimestampMixin, SoftArchiveMixin):
    __tablename__ = "mutual_funds"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    fund_name: Mapped[str] = mapped_column(String(200), nullable=False)
    amfi_scheme_code: Mapped[str | None] = mapped_column(String(30), nullable=True, index=True)
    amc: Mapped[str] = mapped_column(String(120), nullable=False)
    scheme_category: Mapped[str] = mapped_column(String(80), nullable=False)  # Equity, Debt, Hybrid, Liquid, ELSS
    plan_type: Mapped[str] = mapped_column(String(20), default="Direct", nullable=False)  # Direct, Regular
    option_type: Mapped[str] = mapped_column(String(20), default="Growth", nullable=False)  # Growth, IDCW
    is_elss: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    expense_ratio: Mapped[Decimal | None] = mapped_column(Numeric(6, 4), nullable=True)
    exit_load_info: Mapped[str | None] = mapped_column(String(150), nullable=True)
    lock_in_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    current_nav: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    last_nav_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    nav_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    sip_paused: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class MutualFundTransaction(Base, IDMixin, TimestampMixin):
    __tablename__ = "mutual_fund_transactions"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    fund_id: Mapped[int] = mapped_column(ForeignKey("mutual_funds.id", ondelete="CASCADE"), nullable=False, index=True)
    tx_type: Mapped[str] = mapped_column(String(30), nullable=False)  # sip, lumpsum, additional, redemption, swp, missed_sip, idcw
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    nav: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    units: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    realised_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    bank_account_id: Mapped[int | None] = mapped_column(ForeignKey("bank_accounts.id", ondelete="RESTRICT"), nullable=True)


class NPSAccount(Base, IDMixin, TimestampMixin, SoftArchiveMixin):
    __tablename__ = "nps_accounts"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    pran_last_four: Mapped[str] = mapped_column(String(4), default="0000", nullable=False)
    tier: Mapped[str] = mapped_column(String(10), nullable=False)  # Tier I, Tier II
    pension_fund_manager: Mapped[str] = mapped_column(String(120), nullable=False)
    equity_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("50.00"), nullable=False)
    corporate_debt_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("30.00"), nullable=False)
    govt_sec_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("20.00"), nullable=False)
    current_corpus: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    total_contributed: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    nps_scheme_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    nps_units: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    current_nav: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    last_nav_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    nav_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class NPSContribution(Base, IDMixin, TimestampMixin):
    __tablename__ = "nps_contributions"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    nps_account_id: Mapped[int] = mapped_column(ForeignKey("nps_accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    contribution_date: Mapped[date] = mapped_column(Date, nullable=False)
    tx_type: Mapped[str] = mapped_column(String(20), default="contribution", nullable=False)  # contribution, withdrawal
    employee_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    employer_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    nav: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    bank_account_id: Mapped[int | None] = mapped_column(ForeignKey("bank_accounts.id", ondelete="RESTRICT"), nullable=True)


class Bond(Base, IDMixin, TimestampMixin, SoftArchiveMixin):
    __tablename__ = "bonds"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    bond_name: Mapped[str] = mapped_column(String(150), nullable=False)
    issuer: Mapped[str] = mapped_column(String(150), nullable=False)
    principal: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    principal_returned: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    outstanding_principal: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    interest_rate: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    purchase_date: Mapped[date] = mapped_column(Date, nullable=False)
    maturity_date: Mapped[date] = mapped_column(Date, nullable=False)
    interest_frequency: Mapped[str] = mapped_column(String(20), nullable=False)  # monthly, quarterly, half_yearly, annual
    expected_interest: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    actual_interest_received: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)  # active, matured, closed


class BondInterestPayment(Base, IDMixin, TimestampMixin):
    __tablename__ = "bond_interest_payments"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    bond_id: Mapped[int] = mapped_column(ForeignKey("bonds.id", ondelete="CASCADE"), nullable=False, index=True)
    payment_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    tds: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    bank_account_id: Mapped[int | None] = mapped_column(ForeignKey("bank_accounts.id", ondelete="RESTRICT"), nullable=True)


class BondPrincipalRepayment(Base, IDMixin, TimestampMixin):
    __tablename__ = "bond_principal_repayments"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    bond_id: Mapped[int] = mapped_column(ForeignKey("bonds.id", ondelete="CASCADE"), nullable=False, index=True)
    repayment_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    bank_account_id: Mapped[int | None] = mapped_column(ForeignKey("bank_accounts.id", ondelete="RESTRICT"), nullable=True)


class FixedDeposit(Base, IDMixin, TimestampMixin, SoftArchiveMixin):
    __tablename__ = "fixed_deposits"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    bank_name: Mapped[str] = mapped_column(String(120), nullable=False)
    fd_number: Mapped[str | None] = mapped_column(String(60), nullable=True)
    principal: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    interest_rate: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    maturity_date: Mapped[date] = mapped_column(Date, nullable=False)
    maturity_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    current_value: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    is_tax_saver: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)


class RecurringDeposit(Base, IDMixin, TimestampMixin, SoftArchiveMixin):
    __tablename__ = "recurring_deposits"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    bank_name: Mapped[str] = mapped_column(String(120), nullable=False)
    monthly_installment: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    interest_rate: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    maturity_date: Mapped[date] = mapped_column(Date, nullable=False)
    total_deposited: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    current_value: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)


class Goal(Base, IDMixin, TimestampMixin, SoftArchiveMixin):
    __tablename__ = "goals"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    category: Mapped[str] = mapped_column(String(50), default="custom", nullable=False)
    target_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    current_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    target_date: Mapped[date] = mapped_column(Date, nullable=False)
    monthly_contribution: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    linked_asset_notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class TaxRecord(Base, IDMixin, TimestampMixin):
    __tablename__ = "tax_records"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    financial_year: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    regime: Mapped[str] = mapped_column(String(10), default="new", nullable=False)  # new, old
    salary_income: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    other_income: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    stcg_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    ltcg_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    deductions_80c: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    deductions_80ccd1b: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    other_deductions: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    tds_paid: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    actual_tax_paid: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    form16_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    form26as_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    ais_tis_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)


class FinancialCalendarEvent(Base, IDMixin, TimestampMixin):
    __tablename__ = "financial_calendar_events"
    __table_args__ = (Index("ix_calendar_user_date", "user_id", "event_date"),)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    # cc_due, emi_due, sip_due, rd_due, nps_due, bond_interest, fd_maturity, rd_maturity
    event_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="upcoming", nullable=False)  # upcoming, completed, overdue
    reference_type: Mapped[str | None] = mapped_column(String(60), nullable=True)
    reference_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

