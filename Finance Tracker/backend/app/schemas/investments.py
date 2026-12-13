from datetime import date
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field


class StockBuyInput(BaseModel):
    company_name: str = Field(min_length=1, max_length=150)
    symbol: str = Field(min_length=1, max_length=30)
    exchange: str = "NSE"
    sector: str = "General"
    purchase_date: date
    quantity: Decimal = Field(gt=0)
    purchase_price: Decimal = Field(gt=0)
    brokerage_and_charges: Decimal = Field(default=Decimal("0.00"), ge=0)
    bank_account_id: Optional[int] = None


class StockSellInput(BaseModel):
    selling_date: date
    quantity_sold: Decimal = Field(gt=0)
    selling_price: Decimal = Field(gt=0)
    transaction_charges: Decimal = Field(default=Decimal("0.00"), ge=0)
    bank_account_id: Optional[int] = None
    remarks: Optional[str] = None


class StockPriceManualUpdate(BaseModel):
    current_price: Decimal = Field(gt=0)
    previous_close: Optional[Decimal] = Field(default=None, gt=0)


class StockHoldingUpdate(BaseModel):
    company_name: str = Field(min_length=1, max_length=150)
    sector: str = Field(default="General", max_length=80)


class CorporateActionInput(BaseModel):
    action_type: str = Field(pattern="^(dividend|split|bonus|rights)$")
    action_date: date
    ratio_or_amount: Decimal = Field(gt=0)
    bank_account_id: Optional[int] = None
    notes: Optional[str] = None


class MutualFundCreate(BaseModel):
    fund_name: str = Field(min_length=1, max_length=200)
    amfi_scheme_code: Optional[str] = None
    amc: str = Field(min_length=1, max_length=120)
    scheme_category: str = Field(min_length=1, max_length=80)
    plan_type: str = Field(default="Direct", pattern="^(Direct|Regular)$")
    option_type: str = Field(default="Growth", pattern="^(Growth|IDCW)$")
    is_elss: bool = False
    expense_ratio: Optional[Decimal] = None
    exit_load_info: Optional[str] = None
    lock_in_days: int = 0
    current_nav: Optional[Decimal] = None
    nav_date: Optional[date] = None


class MutualFundUpdate(BaseModel):
    fund_name: str = Field(min_length=1, max_length=200)
    amc: str = Field(min_length=1, max_length=120)
    scheme_category: str = Field(min_length=1, max_length=80)


class MutualFundTxCreate(BaseModel):
    tx_type: str = Field(pattern="^(sip|lumpsum|additional|redemption|swp|missed_sip|idcw)$")
    transaction_date: date
    amount: Decimal = Field(ge=0)
    nav: Decimal = Field(gt=0)
    units: Optional[Decimal] = None
    bank_account_id: Optional[int] = None


class NPSAccountCreate(BaseModel):
    pran_last_four: str = Field(default="0000", min_length=4, max_length=4)
    tier: str = Field(pattern="^(Tier I|Tier II)$")
    pension_fund_manager: str = Field(min_length=1, max_length=120)
    equity_pct: Decimal = Field(default=Decimal("50.00"), ge=0, le=100)
    corporate_debt_pct: Decimal = Field(default=Decimal("30.00"), ge=0, le=100)
    govt_sec_pct: Decimal = Field(default=Decimal("20.00"), ge=0, le=100)
    current_corpus: Decimal = Field(default=Decimal("0.00"), ge=0)
    nps_scheme_code: Optional[str] = Field(default=None, max_length=20)


class NPSAccountUpdate(BaseModel):
    pension_fund_manager: str = Field(min_length=1, max_length=120)
    equity_pct: Decimal = Field(ge=0, le=100)
    corporate_debt_pct: Decimal = Field(ge=0, le=100)
    govt_sec_pct: Decimal = Field(ge=0, le=100)
    nps_scheme_code: Optional[str] = Field(default=None, max_length=20)


class NPSContributionCreate(BaseModel):
    contribution_date: date
    tx_type: str = Field(default="contribution", pattern="^(contribution|withdrawal)$")
    employee_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    employer_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    nav: Optional[Decimal] = None
    bank_account_id: Optional[int] = None


class BondCreate(BaseModel):
    bond_name: str = Field(min_length=1, max_length=150)
    issuer: str = Field(min_length=1, max_length=150)
    principal: Decimal = Field(gt=0)
    interest_rate: Decimal = Field(gt=0)
    purchase_date: date
    maturity_date: date
    interest_frequency: str = Field(pattern="^(monthly|quarterly|half_yearly|annual)$")
    expected_interest: Decimal = Field(default=Decimal("0.00"), ge=0)
    bank_account_id: Optional[int] = None


class BondUpdate(BaseModel):
    bond_name: str = Field(min_length=1, max_length=150)
    issuer: str = Field(min_length=1, max_length=150)
    interest_rate: Decimal = Field(gt=0)
    maturity_date: date


class BondInterestInput(BaseModel):
    payment_date: date
    amount: Decimal = Field(gt=0)
    tds: Decimal = Field(default=Decimal("0.00"), ge=0)
    bank_account_id: Optional[int] = None


class BondPrincipalRepayInput(BaseModel):
    repayment_date: date
    amount: Decimal = Field(gt=0)
    bank_account_id: Optional[int] = None


class FDCreate(BaseModel):
    bank_name: str = Field(min_length=1, max_length=120)
    fd_number: Optional[str] = None
    principal: Decimal = Field(gt=0)
    interest_rate: Decimal = Field(gt=0)
    start_date: date
    maturity_date: date
    maturity_amount: Decimal = Field(gt=0)
    is_tax_saver: bool = False
    bank_account_id: Optional[int] = None


class RDCreate(BaseModel):
    bank_name: str = Field(min_length=1, max_length=120)
    monthly_installment: Decimal = Field(gt=0)
    interest_rate: Decimal = Field(gt=0)
    start_date: date
    maturity_date: date
    total_deposited: Decimal = Field(default=Decimal("0.00"), ge=0)
    current_value: Decimal = Field(default=Decimal("0.00"), ge=0)


class GenericInvestmentCreate(BaseModel):
    asset_class: str = Field(pattern="^(ppf|etf|gold|other)$")
    name: str = Field(min_length=1, max_length=180)
    invested_amount: Decimal = Field(ge=0)
    current_value: Decimal = Field(ge=0)
    liquidity_tier: str = Field(default="not_immediate", pattern="^(immediate|within_two_days|not_immediate)$")
    maturity_date: Optional[date] = None
    notes: Optional[str] = None
    symbol: Optional[str] = Field(default=None, max_length=30)
    units: Optional[Decimal] = Field(default=None, gt=0)
    unit_price: Optional[Decimal] = Field(default=None, gt=0)
    interest_rate: Optional[Decimal] = Field(default=None, ge=0, le=100)
    gold_karat: Optional[int] = Field(default=None, description="Gold purity: 18, 22, or 24 karat")
