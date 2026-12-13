from datetime import date
from decimal import Decimal
from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator, model_validator


class BankAccountCreate(BaseModel):
    bank_name: str = Field(min_length=1, max_length=120)
    account_nickname: str = Field(min_length=1, max_length=120)
    account_type: str = Field(pattern="^(savings|salary|current|liquid)$")
    opening_balance: Decimal = Decimal("0.00")
    is_emergency_accessible: bool = True


class BankAccountUpdate(BaseModel):
    bank_name: str = Field(min_length=1, max_length=120)
    account_nickname: str = Field(min_length=1, max_length=120)
    account_type: str = Field(pattern="^(savings|salary|current|liquid)$")
    is_emergency_accessible: bool = True


class BankAccountAdjustment(BaseModel):
    new_balance: Decimal
    adjustment_date: date
    reason: str = Field(min_length=2, max_length=300)


class FriendCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    contact: Optional[str] = None


class ExpenseSplitInput(BaseModel):
    friend_id: int
    share_amount: Decimal = Field(gt=0)


class ExpenseOptionCreate(BaseModel):
    option_type: Literal["expense_type", "category", "payment_method"]
    value: str = Field(min_length=1, max_length=80)
    parent_value: Optional[str] = Field(default=None, max_length=60)

    @field_validator("value")
    @classmethod
    def trim_value(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Option name cannot be blank")
        return value

    @model_validator(mode="after")
    def validate_parent(self):
        if self.option_type == "category" and not (self.parent_value or "").strip():
            raise ValueError("Select the expense type this category belongs to")
        if self.option_type != "category" and self.parent_value:
            raise ValueError("Only categories can have a parent expense type")
        if self.parent_value is not None:
            self.parent_value = self.parent_value.strip()
        return self


class ExpenseCreate(BaseModel):
    transaction_date: date
    total_amount_paid: Decimal = Field(gt=0)
    description: str = Field(min_length=1, max_length=300)
    expense_type: str = Field(min_length=1, max_length=60)
    category: str = Field(min_length=1, max_length=80)
    subcategory: Optional[str] = None
    payment_method: str = Field(min_length=1, max_length=40)
    bank_account_id: Optional[int] = None
    credit_card_id: Optional[int] = None
    amount_spent_for_friends: Decimal = Field(default=Decimal("0.00"), ge=0)
    personal_expense: Optional[Decimal] = Field(default=None, ge=0)
    amount_recovered: Decimal = Field(default=Decimal("0.00"), ge=0)
    remarks: Optional[str] = None
    splits: List[ExpenseSplitInput] = []
    client_tx_id: Optional[str] = None


class ExpenseRecoverInput(BaseModel):
    amount_recovered: Decimal = Field(gt=0)
    friend_id: Optional[int] = None
    bank_account_id: Optional[int] = None
    recovery_date: date


class IncomeCreate(BaseModel):
    income_type: str = Field(pattern="^(salary|bank_interest|stock_dividend|bond_interest|fd_interest|rd_interest|other)$")
    source: str = Field(min_length=1, max_length=150)
    amount: Decimal = Field(gt=0)
    tds: Decimal = Field(default=Decimal("0.00"), ge=0)
    income_date: date
    status: str = Field(default="received", pattern="^(expected|received)$")
    bank_account_id: Optional[int] = None
    remarks: Optional[str] = None

    @model_validator(mode="after")
    def validate_tds(self):
        if self.tds > self.amount:
            raise ValueError("TDS cannot exceed gross income")
        return self


class MonthlySummaryUpsert(BaseModel):
    month_key: str = Field(pattern="^\\d{4}-\\d{2}$")
    salary: Decimal = Field(ge=0)
    total_expenses: Decimal = Field(ge=0)
    additional_income: Decimal = Field(default=Decimal("0.00"), ge=0)
    remarks: Optional[str] = None


class SharedLimitCreate(BaseModel):
    group_name: str = Field(min_length=1, max_length=120)
    total_limit: Decimal = Field(gt=0)


class CreditCardCreate(BaseModel):
    bank_name: str = Field(min_length=1, max_length=120)
    card_name: str = Field(min_length=1, max_length=120)
    last_four_digits: str = Field(min_length=4, max_length=4, pattern="^\\d{4}$")
    credit_limit: Decimal = Field(gt=0)
    shared_limit_id: Optional[int] = None
    outstanding_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    billing_cycle_day: int = Field(default=1, ge=1, le=28)
    statement_day: int = Field(default=15, ge=1, le=28)
    due_day: int = Field(default=5, ge=1, le=28)
    reward_points: int = Field(default=0, ge=0)
    reward_mode: str = Field(default="points", pattern="^(points|cashback)$")


class CreditCardUpdate(BaseModel):
    bank_name: str = Field(min_length=1, max_length=120)
    card_name: str = Field(min_length=1, max_length=120)
    last_four_digits: str = Field(min_length=4, max_length=4, pattern="^\\d{4}$")
    credit_limit: Decimal = Field(gt=0)
    shared_limit_id: Optional[int] = None
    billing_cycle_day: int = Field(default=1, ge=1, le=28)
    statement_day: int = Field(default=15, ge=1, le=28)
    due_day: int = Field(default=5, ge=1, le=28)
    reward_mode: str = Field(default="points", pattern="^(points|cashback)$")


class CreditCardStatementCreate(BaseModel):
    statement_date: date
    payment_due_date: date
    statement_amount: Decimal = Field(ge=0)
    minimum_amount_due: Decimal = Field(ge=0)
    total_amount_due: Decimal = Field(ge=0)


class CreditCardPaymentCreate(BaseModel):
    bank_account_id: int
    statement_id: Optional[int] = None
    amount_paid: Decimal = Field(gt=0)
    payment_date: date
    remarks: Optional[str] = None


class RewardPointUpdate(BaseModel):
    event_date: date
    event_type: str = Field(pattern="^(earned|redeemed|expired|cashback)$")
    points: int = Field(default=0, ge=0)
    description: Optional[str] = Field(default=None, max_length=200)
    redemption_kind: Optional[str] = Field(default=None, pattern="^(coupon|cashback|other)$")
    cashback_amount: Optional[Decimal] = Field(default=None, gt=0)
    bank_account_id: Optional[int] = None


class LiabilityCreate(BaseModel):
    liability_name: str = Field(min_length=1, max_length=150)
    liability_type: str = Field(pattern="^(no_cost_emi|regular_emi|bnpl|personal_loan|education_loan|vehicle_loan|other)$")
    provider: str = Field(min_length=1, max_length=120)
    original_purchase_amount: Decimal = Field(gt=0)
    principal: Decimal = Field(gt=0)
    interest_rate: Decimal = Field(default=Decimal("0.00"), ge=0)
    gst_total: Decimal = Field(default=Decimal("0.00"), ge=0)
    processing_fee: Decimal = Field(default=Decimal("0.00"), ge=0)
    total_payable: Decimal = Field(gt=0)
    monthly_emi: Decimal = Field(gt=0)
    total_tenure: int = Field(gt=0)
    start_date: date
    end_date: date
    payment_due_day: int = Field(default=5, ge=1, le=28)


class InstallmentPayInput(BaseModel):
    paid_date: date
    principal_component: Decimal = Field(ge=0)
    interest_component: Decimal = Field(default=Decimal("0.00"), ge=0)
    gst_component: Decimal = Field(default=Decimal("0.00"), ge=0)
    other_charges: Decimal = Field(default=Decimal("0.00"), ge=0)
    bank_account_id: Optional[int] = None
    is_prepayment: bool = False

    @model_validator(mode="after")
    def require_positive_payment(self):
        if self.principal_component + self.interest_component + self.gst_component + self.other_charges <= 0:
            raise ValueError("Installment components must add up to a positive payment")
        return self
