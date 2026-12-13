from datetime import date
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field, model_validator


class BudgetCreate(BaseModel):
    month_key: str = Field(pattern="^\\d{4}-\\d{2}$")
    category: str = Field(min_length=1, max_length=80)
    planned_amount: Decimal = Field(gt=0)
    period_start: Optional[date] = None
    period_end: Optional[date] = None


class GoalCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    category: str = "custom"
    target_amount: Decimal = Field(gt=0)
    current_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    target_date: date
    monthly_contribution: Decimal = Field(default=Decimal("0.00"), ge=0)
    linked_asset_notes: Optional[str] = None


class RecurringCreate(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    tx_kind: str = Field(pattern="^(sip|rd|nps|emi|rent|subscription|utility)$")
    amount: Decimal = Field(gt=0)
    frequency: str = Field(pattern="^(daily|weekly|monthly|quarterly|yearly)$")
    start_date: date
    end_date: Optional[date] = None
    next_due_date: date
    bank_account_id: Optional[int] = None
    credit_card_id: Optional[int] = None

    @model_validator(mode="after")
    def validate_payment_source(self):
        if (self.bank_account_id is None) == (self.credit_card_id is None):
            raise ValueError("Choose exactly one bank account or credit card")
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("End date cannot precede start date")
        if self.next_due_date < self.start_date:
            raise ValueError("Next due date cannot precede start date")
        return self


class TaxRecordUpsert(BaseModel):
    financial_year: str = Field(pattern="^\\d{4}-\\d{2}$")
    regime: str = Field(default="new", pattern="^(new|old)$")
    salary_income: Decimal = Field(default=Decimal("0.00"), ge=0)
    other_income: Decimal = Field(default=Decimal("0.00"), ge=0)
    stcg_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    ltcg_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    deductions_80c: Decimal = Field(default=Decimal("0.00"), ge=0)
    deductions_80ccd1b: Decimal = Field(default=Decimal("0.00"), ge=0)
    other_deductions: Decimal = Field(default=Decimal("0.00"), ge=0)
    tds_paid: Decimal = Field(default=Decimal("0.00"), ge=0)
    actual_tax_paid: Decimal = Field(default=Decimal("0.00"), ge=0)
    form16_ref: Optional[str] = None
    form26as_ref: Optional[str] = None
    ais_tis_ref: Optional[str] = None
