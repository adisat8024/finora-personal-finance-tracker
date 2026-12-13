"""Financial Calculators Engine.

All calculations use Decimal precision for monetary outputs and documented
compounding conventions. Every result is clearly labeled as an estimate.
"""
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional

from app.core.config import to_decimal


def calculate_emi(principal: Decimal, annual_rate: Decimal, tenure_months: int) -> dict:
    p = to_decimal(principal)
    r_annual = Decimal(str(annual_rate))
    if tenure_months <= 0:
        raise ValueError("Tenure must be positive")
    if r_annual == Decimal("0"):
        emi = to_decimal(p / tenure_months)
        total_payment = to_decimal(emi * tenure_months)
        return {
            "monthly_emi": emi,
            "total_principal": p,
            "total_interest": Decimal("0.00"),
            "total_payment": total_payment,
            "schedule": [],
            "formula": "EMI = P / N (0% interest)",
        }

    r = (r_annual / Decimal("12")) / Decimal("100")
    one_plus_r_n = (Decimal("1") + r) ** tenure_months
    emi_raw = (p * r * one_plus_r_n) / (one_plus_r_n - Decimal("1"))
    emi = to_decimal(emi_raw)

    balance = p
    total_interest = Decimal("0.00")
    schedule: List[dict] = []
    for m in range(1, tenure_months + 1):
        interest_m = to_decimal(balance * r)
        principal_m = to_decimal(emi - interest_m) if m < tenure_months else balance
        if principal_m > balance:
            principal_m = balance
        balance = to_decimal(balance - principal_m)
        total_interest = to_decimal(total_interest + interest_m)
        schedule.append({
            "month": m,
            "emi": to_decimal(principal_m + interest_m),
            "principal": principal_m,
            "interest": interest_m,
            "remaining_balance": balance,
        })

    return {
        "monthly_emi": emi,
        "total_principal": p,
        "total_interest": total_interest,
        "total_payment": to_decimal(p + total_interest),
        "schedule": schedule[:360],
        "formula": "EMI = P * r * (1+r)^n / ((1+r)^n - 1)",
    }


def calculate_sip(
    monthly_investment: Decimal,
    annual_rate: Decimal,
    years: int,
    step_up_pct: Optional[Decimal] = None,
) -> dict:
    """SIP & Step-up SIP calculator with optional annual step-up percentage."""
    p = to_decimal(monthly_investment)
    r_annual = Decimal(str(annual_rate))
    r_monthly = (r_annual / Decimal("12")) / Decimal("100")
    step = Decimal(str(step_up_pct or "0")) / Decimal("100")

    total_invested = Decimal("0.00")
    corpus = Decimal("0.00")
    current_monthly = p
    yearly_breakdown: List[dict] = []

    for yr in range(1, years + 1):
        yr_invested = Decimal("0.00")
        for _ in range(12):
            corpus = (corpus + current_monthly) * (Decimal("1") + r_monthly)
            yr_invested += current_monthly
        total_invested += yr_invested
        yearly_breakdown.append({
            "year": yr,
            "monthly_sip": to_decimal(current_monthly),
            "yearly_invested": to_decimal(yr_invested),
            "total_invested": to_decimal(total_invested),
            "corpus": to_decimal(corpus),
            "estimated_returns": to_decimal(corpus - total_invested),
        })
        if step > Decimal("0"):
            current_monthly = current_monthly * (Decimal("1") + step)

    final_corpus = to_decimal(corpus)
    invested = to_decimal(total_invested)
    return {
        "total_invested": invested,
        "estimated_returns": to_decimal(final_corpus - invested),
        "final_corpus": final_corpus,
        "yearly_breakdown": yearly_breakdown,
        "is_estimate": True,
        "formula": "Monthly compounding FV with optional annual step-up",
    }


def calculate_swp(
    initial_corpus: Decimal,
    monthly_withdrawal: Decimal,
    annual_rate: Decimal,
    years: int,
) -> dict:
    corpus = to_decimal(initial_corpus)
    w = to_decimal(monthly_withdrawal)
    r_monthly = (Decimal(str(annual_rate)) / Decimal("12")) / Decimal("100")
    total_withdrawn = Decimal("0.00")
    yearly_breakdown = []

    for yr in range(1, years + 1):
        for _ in range(12):
            if corpus <= Decimal("0"):
                break
            corpus = corpus * (Decimal("1") + r_monthly) - w
            if corpus < Decimal("0"):
                total_withdrawn += w + corpus
                corpus = Decimal("0.00")
            else:
                total_withdrawn += w
        yearly_breakdown.append({
            "year": yr,
            "total_withdrawn": to_decimal(total_withdrawn),
            "remaining_corpus": to_decimal(corpus),
        })

    return {
        "initial_corpus": to_decimal(initial_corpus),
        "total_withdrawn": to_decimal(total_withdrawn),
        "final_corpus": to_decimal(corpus),
        "yearly_breakdown": yearly_breakdown,
        "is_estimate": True,
    }


def calculate_fd(principal: Decimal, annual_rate: Decimal, years: Decimal, compounds_per_year: int = 4) -> dict:
    p = Decimal(str(principal))
    r = Decimal(str(annual_rate)) / Decimal("100")
    n = Decimal(str(compounds_per_year))
    t = Decimal(str(years))
    # A = P * (1 + r/n)^(n*t) using float power for fractional exponents, quantized back to Decimal
    factor = (1.0 + float(r) / float(n)) ** (float(n) * float(t))
    maturity = to_decimal(float(p) * factor)
    return {
        "invested": to_decimal(p),
        "estimated_returns": to_decimal(maturity - to_decimal(p)),
        "maturity_amount": maturity,
        "is_estimate": True,
        "formula": "A = P * (1 + r/n)^(n*t) (Quarterly compounding default)",
    }


def calculate_rd(monthly_deposit: Decimal, annual_rate: Decimal, months: int) -> dict:
    p = Decimal(str(monthly_deposit))
    r = float(Decimal(str(annual_rate)) / Decimal("100"))
    # Standard Indian bank RD formula with quarterly compounding
    maturity_float = 0.0
    for m in range(months, 0, -1):
        t_years = m / 12.0
        maturity_float += float(p) * ((1.0 + r / 4.0) ** (4.0 * t_years))
    maturity = to_decimal(maturity_float)
    invested = to_decimal(p * months)
    return {
        "total_invested": invested,
        "estimated_returns": to_decimal(maturity - invested),
        "maturity_amount": maturity,
        "is_estimate": True,
        "formula": "Quarterly compounded monthly deposit series",
    }


def calculate_ppf(yearly_investment: Decimal, years: int = 15, annual_rate: Decimal = Decimal("7.1")) -> dict:
    p = to_decimal(yearly_investment)
    r = Decimal(str(annual_rate)) / Decimal("100")
    balance = Decimal("0.00")
    total_invested = Decimal("0.00")
    breakdown = []
    for yr in range(1, years + 1):
        balance = to_decimal((balance + p) * (Decimal("1") + r))
        total_invested = to_decimal(total_invested + p)
        breakdown.append({
            "year": yr,
            "total_invested": total_invested,
            "corpus": balance,
            "estimated_returns": to_decimal(balance - total_invested),
        })
    return {
        "total_invested": total_invested,
        "estimated_returns": to_decimal(balance - total_invested),
        "maturity_amount": balance,
        "yearly_breakdown": breakdown,
        "is_estimate": True,
    }


def calculate_lumpsum(principal: Decimal, annual_rate: Decimal, years: int) -> dict:
    p = Decimal(str(principal))
    r = Decimal(str(annual_rate)) / Decimal("100")
    corpus = to_decimal(p * ((Decimal("1") + r) ** years))
    return {
        "total_invested": to_decimal(p),
        "estimated_returns": to_decimal(corpus - to_decimal(p)),
        "final_corpus": corpus,
        "is_estimate": True,
    }


def calculate_cagr(initial_value: Decimal, final_value: Decimal, years: Decimal) -> dict:
    if initial_value <= 0 or years <= 0:
        raise ValueError("Initial value and years must be positive")
    cagr = ((float(final_value) / float(initial_value)) ** (1.0 / float(years)) - 1.0) * 100.0
    return {
        "cagr_percent": Decimal(str(cagr)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        "formula": "CAGR = ((Ending / Beginning)^(1/n) - 1) * 100",
    }


def calculate_simple_interest(principal: Decimal, annual_rate: Decimal, years: Decimal) -> dict:
    p = to_decimal(principal)
    si = to_decimal((p * Decimal(str(annual_rate)) * Decimal(str(years))) / Decimal("100"))
    return {
        "principal": p,
        "interest": si,
        "total_amount": to_decimal(p + si),
    }


def calculate_compound_interest(principal: Decimal, annual_rate: Decimal, years: Decimal, frequency: int = 1) -> dict:
    return calculate_fd(principal, annual_rate, years, compounds_per_year=frequency)


def calculate_inflation(present_amount: Decimal, inflation_rate: Decimal, years: int) -> dict:
    p = Decimal(str(present_amount))
    r = Decimal(str(inflation_rate)) / Decimal("100")
    future_cost = to_decimal(p * ((Decimal("1") + r) ** years))
    purchasing_power = to_decimal(p / ((Decimal("1") + r) ** years))
    return {
        "present_amount": to_decimal(p),
        "future_cost": future_cost,
        "purchasing_power_of_present_amount": purchasing_power,
        "is_estimate": True,
    }


def calculate_indian_income_tax(
    gross_salary: Decimal,
    other_income: Decimal,
    stcg: Decimal,
    ltcg: Decimal,
    deductions_80c: Decimal,
    deductions_80ccd1b: Decimal,
    other_deductions: Decimal,
    regime: str = "new",
) -> dict:
    """Estimated Indian Income Tax calculation (New vs Old Regime, FY 2025-26/2026-27 rules)."""
    salary = to_decimal(gross_salary)
    other = to_decimal(other_income)
    stcg_amt = to_decimal(stcg)
    ltcg_amt = to_decimal(ltcg)

    std_deduction = Decimal("75000.00") if regime == "new" else Decimal("50000.00")
    taxable_salary = max(Decimal("0.00"), salary - std_deduction)
    normal_income = taxable_salary + other

    if regime == "old":
        capped_80c = min(to_decimal(deductions_80c), Decimal("150000.00"))
        capped_nps = min(to_decimal(deductions_80ccd1b), Decimal("50000.00"))
        normal_income = max(Decimal("0.00"), normal_income - capped_80c - capped_nps - to_decimal(other_deductions))
        # Old Regime Slabs
        slab_tax = Decimal("0.00")
        if normal_income > Decimal("1000000"):
            slab_tax += (normal_income - Decimal("1000000")) * Decimal("0.30")
            slab_tax += Decimal("500000") * Decimal("0.20")
            slab_tax += Decimal("250000") * Decimal("0.05")
        elif normal_income > Decimal("500000"):
            slab_tax += (normal_income - Decimal("500000")) * Decimal("0.20")
            slab_tax += Decimal("250000") * Decimal("0.05")
        elif normal_income > Decimal("250000"):
            slab_tax += (normal_income - Decimal("250000")) * Decimal("0.05")
        if normal_income <= Decimal("500000"):
            slab_tax = Decimal("0.00")
    else:
        # New Regime Slabs (FY 2025-26 / 2026-27)
        slabs = [
            (Decimal("400000"), Decimal("0.00")),
            (Decimal("400000"), Decimal("0.05")),
            (Decimal("400000"), Decimal("0.10")),
            (Decimal("400000"), Decimal("0.15")),
            (Decimal("400000"), Decimal("0.20")),
            (Decimal("400000"), Decimal("0.25")),
        ]
        rem = normal_income
        slab_tax = Decimal("0.00")
        for width, rate in slabs:
            if rem <= Decimal("0"):
                break
            chunk = min(rem, width)
            slab_tax += chunk * rate
            rem -= chunk
        if rem > Decimal("0"):
            slab_tax += rem * Decimal("0.30")
        if normal_income <= Decimal("1200000"):
            slab_tax = Decimal("0.00")

    # Capital gains (Indian FY 2024-25 onwards: STCG 20%, LTCG 12.5% above 1.25L exemption)
    stcg_tax = stcg_amt * Decimal("0.20")
    ltcg_taxable = max(Decimal("0.00"), ltcg_amt - Decimal("125000.00"))
    ltcg_tax = ltcg_taxable * Decimal("0.125")

    base_tax = to_decimal(slab_tax + stcg_tax + ltcg_tax)
    cess = to_decimal(base_tax * Decimal("0.04"))
    total_estimated_tax = to_decimal(base_tax + cess)

    return {
        "regime": regime,
        "taxable_normal_income": to_decimal(normal_income),
        "slab_tax": to_decimal(slab_tax),
        "stcg_tax": to_decimal(stcg_tax),
        "ltcg_tax": to_decimal(ltcg_tax),
        "health_and_education_cess": cess,
        "estimated_total_tax": total_estimated_tax,
        "is_estimate": True,
    }
