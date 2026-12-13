import csv
import io
from datetime import date, datetime, timedelta, timezone
from dateutil.relativedelta import relativedelta
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import IST, get_fy_bounds, get_indian_fy, to_decimal
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.banking import AccountTransaction, BankAccount, Income
from app.models.credit_liabilities import CreditCard, Liability
from app.models.expenses import Budget, Expense, RecurringTransaction
from app.models.investments import (
    Bond,
    FinancialCalendarEvent,
    FixedDeposit,
    Goal,
    Investment,
    MutualFund,
    MutualFundTransaction,
    NPSAccount,
    RecurringDeposit,
    StockHolding,
    StockPurchaseLot,
    TaxRecord,
)
from app.models.user import AuditLog, Notification, User
from app.schemas.planning import BudgetCreate, GoalCreate, RecurringCreate, TaxRecordUpsert
from app.services.accounting import post_bank_transaction, post_credit_card_charge
from app.services.calculators import (
    calculate_cagr,
    calculate_compound_interest,
    calculate_emi,
    calculate_fd,
    calculate_indian_income_tax,
    calculate_inflation,
    calculate_lumpsum,
    calculate_ppf,
    calculate_rd,
    calculate_simple_interest,
    calculate_sip,
    calculate_swp,
)

router = APIRouter(tags=["Dashboard, Planning, Analytics & Tools"])


async def _compute_portfolio_totals(db: AsyncSession, user_id: int) -> dict:
    """Single source of truth for assets, investments, emergency liquidity, and liabilities."""
    # Bank accounts
    banks = (await db.execute(select(BankAccount).where(BankAccount.user_id == user_id, BankAccount.is_archived.is_(False)))).scalars().all()
    bank_total = sum((b.current_balance for b in banks), Decimal("0.00"))
    bank_emergency = sum((b.current_balance for b in banks if b.is_emergency_accessible), Decimal("0.00"))

    # Stocks
    holdings = (await db.execute(select(StockHolding).where(StockHolding.user_id == user_id, StockHolding.is_archived.is_(False)))).scalars().all()
    stock_val = Decimal("0.00")
    for h in holdings:
        lots = (await db.execute(select(StockPurchaseLot).where(StockPurchaseLot.holding_id == h.id, StockPurchaseLot.remaining_quantity > 0))).scalars().all()
        qty = sum((l.remaining_quantity for l in lots), Decimal("0.0000"))
        if h.current_price is not None:
            stock_val += to_decimal(qty * h.current_price)
        else:
            for l in lots:
                stock_val += to_decimal((l.total_purchase_cost / l.quantity) * l.remaining_quantity)

    # Mutual funds
    mfs = (await db.execute(select(MutualFund).where(MutualFund.user_id == user_id, MutualFund.is_archived.is_(False)))).scalars().all()
    mf_val = Decimal("0.00")
    liquid_mf_val = Decimal("0.00")
    for f in mfs:
        txs = (await db.execute(select(MutualFundTransaction).where(MutualFundTransaction.fund_id == f.id))).scalars().all()
        units = Decimal("0.0000")
        inv = Decimal("0.00")
        for t in txs:
            if t.tx_type in ("sip", "lumpsum", "additional"):
                units += t.units
                inv += t.amount
            elif t.tx_type in ("redemption", "swp"):
                units -= t.units
        val = to_decimal(units * f.current_nav) if f.current_nav is not None else to_decimal(inv)
        mf_val += val
        if not f.is_elss and f.scheme_category.lower() in ("liquid", "overnight", "money market", "debt"):
            liquid_mf_val += val

    # NPS (NEVER emergency accessible)
    nps_list = (await db.execute(select(NPSAccount).where(NPSAccount.user_id == user_id, NPSAccount.is_archived.is_(False)))).scalars().all()
    nps_val = sum((n.current_corpus for n in nps_list), Decimal("0.00"))

    # Bonds (Use outstanding_principal — NEVER count returned principal as active bond investment or emergency liquidity)
    bonds = (await db.execute(select(Bond).where(Bond.user_id == user_id, Bond.is_archived.is_(False)))).scalars().all()
    bond_val = sum((b.outstanding_principal for b in bonds if b.status == "active"), Decimal("0.00"))

    # FD & RD
    fds = (await db.execute(select(FixedDeposit).where(FixedDeposit.user_id == user_id, FixedDeposit.is_archived.is_(False)))).scalars().all()
    fd_val = sum((f.current_value for f in fds if f.status == "active"), Decimal("0.00"))
    fd_emergency = sum((f.current_value for f in fds if f.status == "active" and not f.is_tax_saver), Decimal("0.00"))

    rds = (await db.execute(select(RecurringDeposit).where(RecurringDeposit.user_id == user_id, RecurringDeposit.is_archived.is_(False)))).scalars().all()
    rd_val = sum((r.current_value for r in rds if r.status == "active"), Decimal("0.00"))

    # Other investments (PPF, ETF, Gold, Other)
    others = (await db.execute(select(Investment).where(Investment.user_id == user_id, Investment.is_archived.is_(False)))).scalars().all()
    other_val = sum((o.current_value for o in others), Decimal("0.00"))
    other_within_two_days = sum((o.current_value for o in others if o.liquidity_tier in ("immediate", "within_two_days")), Decimal("0.00"))

    total_investments = to_decimal(stock_val + mf_val + nps_val + bond_val + fd_val + rd_val + other_val)
    total_assets = to_decimal(bank_total + total_investments)

    # Liabilities & Credit Cards
    cards = (await db.execute(select(CreditCard).where(CreditCard.user_id == user_id, CreditCard.is_archived.is_(False)))).scalars().all()
    cc_outstanding = sum((c.outstanding_amount for c in cards), Decimal("0.00"))

    liabs = (await db.execute(select(Liability).where(Liability.user_id == user_id, Liability.status == "active", Liability.is_archived.is_(False)))).scalars().all()
    loan_outstanding = sum((l.outstanding_principal for l in liabs), Decimal("0.00"))
    total_liabilities = to_decimal(cc_outstanding + loan_outstanding)

    return {
        "bank_balance": to_decimal(bank_total),
        "current_investment_value": total_investments,
        "total_assets": total_assets,
        "credit_card_outstanding": to_decimal(cc_outstanding),
        "loan_outstanding": to_decimal(loan_outstanding),
        "outstanding_liabilities": total_liabilities,
        "net_worth": to_decimal(total_assets - total_liabilities),
        "emergency_breakdown": {
            "immediately_accessible": to_decimal(bank_emergency),
            "within_two_days": to_decimal(liquid_mf_val + fd_emergency + other_within_two_days),
            "not_immediately_accessible": to_decimal(nps_val + bond_val + rd_val + (stock_val)),
            "total_emergency_accessible": to_decimal(bank_emergency + liquid_mf_val + fd_emergency + other_within_two_days),
        },
        "allocation": {
            "Stocks": to_decimal(stock_val),
            "Mutual Funds": to_decimal(mf_val),
            "NPS": to_decimal(nps_val),
            "Bonds": to_decimal(bond_val),
            "Fixed Deposits": to_decimal(fd_val),
            "Recurring Deposits": to_decimal(rd_val),
            "Other (PPF/ETF/Gold)": to_decimal(other_val),
        },
    }


@router.get("/dashboard/summary")
async def get_dashboard_summary(
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    fy: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    today = datetime.now(IST).date()
    if fy:
        s_date, e_date = get_fy_bounds(fy)
    elif start_date and end_date:
        s_date, e_date = start_date, end_date
    else:
        s_date = today.replace(day=1)
        e_date = today

    incomes = (
        await db.execute(
            select(Income).where(
                Income.user_id == current_user.id,
                Income.income_date >= s_date,
                Income.income_date <= e_date,
                Income.status == "received",
                Income.is_archived.is_(False),
            )
        )
    ).scalars().all()
    total_salary = sum((i.amount for i in incomes if i.income_type == "salary"), Decimal("0.00"))
    total_other_income = sum((i.amount for i in incomes if i.income_type != "salary"), Decimal("0.00"))

    expenses = (
        await db.execute(
            select(Expense).where(
                Expense.user_id == current_user.id,
                Expense.transaction_date >= s_date,
                Expense.transaction_date <= e_date,
                Expense.is_archived.is_(False),
            )
        )
    ).scalars().all()
    period_expenses = sum((e.personal_expense for e in expenses), Decimal("0.00"))

    txs = (
        await db.execute(
            select(AccountTransaction)
            .where(AccountTransaction.user_id == current_user.id)
            .order_by(AccountTransaction.transaction_date.desc(), AccountTransaction.id.desc())
            .limit(10)
        )
    ).scalars().all()

    portfolio = await _compute_portfolio_totals(db, current_user.id)
    return {
        "period": {"start_date": s_date, "end_date": e_date, "fy": fy or get_indian_fy(today)},
        "cards": {
            "total_salary_received": to_decimal(total_salary),
            "total_other_income": to_decimal(total_other_income),
            "current_month_expenses": to_decimal(period_expenses),
            "outstanding_liabilities": portfolio["outstanding_liabilities"],
            "current_investment_value": portfolio["current_investment_value"],
            "total_assets": portfolio["total_assets"],
            "credit_card_outstanding": portfolio["credit_card_outstanding"],
            "emergency_accessible_investments": portfolio["emergency_breakdown"]["total_emergency_accessible"],
            "net_worth": portfolio["net_worth"],
        },
        "allocation": portfolio["allocation"],
        "emergency_breakdown": portfolio["emergency_breakdown"],
        "recent_transactions": txs,
    }


@router.get("/analytics/summary")
async def get_analytics_summary(
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    fy: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    today = datetime.now(IST).date()
    if fy:
        start, end = get_fy_bounds(fy)
    elif start_date and end_date:
        if end_date < start_date:
            raise HTTPException(status_code=400, detail="End date must be on or after start date")
        start, end = start_date, end_date
    else:
        end = today
        start = (today.replace(day=1) - relativedelta(months=11)).replace(day=1)

    expenses = (await db.execute(select(Expense).where(
        Expense.user_id == current_user.id,
        Expense.is_archived.is_(False),
        Expense.transaction_date >= start,
        Expense.transaction_date <= end,
    ))).scalars().all()
    incomes = (await db.execute(select(Income).where(
        Income.user_id == current_user.id,
        Income.is_archived.is_(False),
        Income.status == "received",
        Income.income_date >= start,
        Income.income_date <= end,
    ))).scalars().all()
    investment_txs = (await db.execute(select(AccountTransaction).where(
        AccountTransaction.user_id == current_user.id,
        AccountTransaction.transaction_date >= start,
        AccountTransaction.transaction_date <= end,
        AccountTransaction.category_tag.in_([
            "stock_purchase", "mf_purchase", "nps_contribution", "bond_purchase", "fd_creation",
        ]),
    ))).scalars().all()

    month_rows: dict[str, dict] = {}
    cursor = start.replace(day=1)
    last_month = end.replace(day=1)
    while cursor <= last_month:
        month_rows[cursor.strftime("%Y-%m")] = {
            "month": cursor.strftime("%Y-%m"), "income": Decimal("0.00"),
            "expenses": Decimal("0.00"), "investments": Decimal("0.00"),
        }
        cursor += relativedelta(months=1)
    categories: dict[str, Decimal] = {}
    for item in incomes:
        month_rows[item.income_date.strftime("%Y-%m")]["income"] += item.amount
    for item in expenses:
        month_rows[item.transaction_date.strftime("%Y-%m")]["expenses"] += item.personal_expense
        categories[item.category] = categories.get(item.category, Decimal("0.00")) + item.personal_expense
    for item in investment_txs:
        month_rows[item.transaction_date.strftime("%Y-%m")]["investments"] += item.amount

    return {
        "period": {"start_date": start, "end_date": end, "fy": fy},
        "monthly": [
            {key: value if key == "month" else to_decimal(value) for key, value in row.items()}
            for row in month_rows.values()
        ],
        "categories": [
            {"name": name, "value": amount}
            for name, amount in sorted(categories.items(), key=lambda pair: pair[1], reverse=True)
        ],
        "totals": {
            "income": to_decimal(sum((item.amount for item in incomes), Decimal("0.00"))),
            "expenses": to_decimal(sum((item.personal_expense for item in expenses), Decimal("0.00"))),
            "investments": to_decimal(sum((item.amount for item in investment_txs), Decimal("0.00"))),
        },
    }


@router.get("/emergency-fund")
async def get_emergency_fund(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    portfolio = await _compute_portfolio_totals(db, current_user.id)
    return {
        "breakdown": portfolio["emergency_breakdown"],
        "note": "NPS, locked ELSS, bonds, and returned bond principal are excluded from emergency-accessible funds.",
        "last_updated": datetime.now(timezone.utc),
    }


@router.get("/calculators/{calc_type}")
async def run_calculator(
    calc_type: str,
    principal: Optional[Decimal] = None,
    monthly_amount: Optional[Decimal] = None,
    annual_rate: Decimal = Decimal("12.0"),
    years: int = 10,
    months: int = 12,
    step_up_pct: Optional[Decimal] = None,
    initial_value: Optional[Decimal] = None,
    final_value: Optional[Decimal] = None,
):
    if calc_type == "emi":
        return calculate_emi(principal or Decimal("500000"), annual_rate, months)
    if calc_type in ("sip", "step_up_sip"):
        return calculate_sip(monthly_amount or Decimal("10000"), annual_rate, years, step_up_pct)
    if calc_type == "swp":
        return calculate_swp(principal or Decimal("2000000"), monthly_amount or Decimal("15000"), annual_rate, years)
    if calc_type == "fd":
        return calculate_fd(principal or Decimal("100000"), annual_rate, Decimal(years))
    if calc_type == "rd":
        return calculate_rd(monthly_amount or Decimal("5000"), annual_rate, months)
    if calc_type == "ppf":
        return calculate_ppf(principal or Decimal("150000"), years, annual_rate)
    if calc_type == "lumpsum":
        return calculate_lumpsum(principal or Decimal("100000"), annual_rate, years)
    if calc_type == "cagr":
        return calculate_cagr(initial_value or Decimal("100000"), final_value or Decimal("200000"), Decimal(years))
    if calc_type == "simple_interest":
        return calculate_simple_interest(principal or Decimal("100000"), annual_rate, Decimal(years))
    if calc_type == "compound_interest":
        return calculate_compound_interest(principal or Decimal("100000"), annual_rate, Decimal(years))
    if calc_type == "inflation":
        return calculate_inflation(principal or Decimal("100000"), annual_rate, years)
    raise HTTPException(status_code=400, detail=f"Unsupported calculator type: {calc_type}")


@router.get("/budgets")
async def list_budgets(month_key: Optional[str] = None, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    stmt = select(Budget).where(Budget.user_id == current_user.id)
    if month_key:
        stmt = stmt.where(Budget.month_key == month_key)
    budgets = (await db.execute(stmt)).scalars().all()
    expenses = (await db.execute(select(Expense).where(Expense.user_id == current_user.id, Expense.is_archived.is_(False)))).scalars().all()
    out = []
    for b in budgets:
        actual = sum(
            (
                e.personal_expense
                for e in expenses
                if e.transaction_date.strftime("%Y-%m") == b.month_key and (b.category == "ALL" or e.category == b.category)
            ),
            Decimal("0.00"),
        )
        util = to_decimal((actual / b.planned_amount) * Decimal("100")) if b.planned_amount > 0 else Decimal("0.00")
        out.append({
            "id": b.id,
            "month_key": b.month_key,
            "category": b.category,
            "planned_amount": b.planned_amount,
            "actual_amount": to_decimal(actual),
            "utilization_pct": util,
            "exceeded": actual > b.planned_amount,
        })
    return out


@router.post("/budgets", status_code=201)
async def create_budget(payload: BudgetCreate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    b = Budget(user_id=current_user.id, **payload.model_dump())
    db.add(b)
    await db.flush()
    return b


@router.get("/goals")
async def list_goals(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(Goal).where(Goal.user_id == current_user.id, Goal.is_archived.is_(False)))
    return res.scalars().all()


@router.post("/goals", status_code=201)
async def create_goal(payload: GoalCreate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    g = Goal(user_id=current_user.id, **payload.model_dump())
    db.add(g)
    await db.flush()
    return g


@router.get("/recurring")
async def list_recurring(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(RecurringTransaction).where(RecurringTransaction.user_id == current_user.id, RecurringTransaction.is_archived.is_(False)))
    return res.scalars().all()


@router.post("/recurring", status_code=201)
async def create_recurring(payload: RecurringCreate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if payload.bank_account_id is not None:
        account = await db.execute(select(BankAccount.id).where(
            BankAccount.id == payload.bank_account_id,
            BankAccount.user_id == current_user.id,
            BankAccount.is_archived.is_(False),
        ))
        if account.scalar_one_or_none() is None:
            raise HTTPException(status_code=404, detail="Bank account not found")
    if payload.credit_card_id is not None:
        card = await db.execute(select(CreditCard.id).where(
            CreditCard.id == payload.credit_card_id,
            CreditCard.user_id == current_user.id,
            CreditCard.is_archived.is_(False),
        ))
        if card.scalar_one_or_none() is None:
            raise HTTPException(status_code=404, detail="Credit card not found")
    r = RecurringTransaction(user_id=current_user.id, **payload.model_dump())
    db.add(r)
    await db.flush()
    return r


@router.post("/recurring/{rec_id}/confirm")
async def confirm_recurring_payment(rec_id: int, paid_date: date, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Never auto-pays without user confirmation."""
    res = await db.execute(select(RecurringTransaction).where(RecurringTransaction.id == rec_id, RecurringTransaction.user_id == current_user.id))
    rec = res.scalar_one_or_none()
    if not rec:
        raise HTTPException(status_code=404, detail="Recurring transaction not found")
    if paid_date < rec.next_due_date or (rec.last_confirmed_date and paid_date <= rec.last_confirmed_date):
        raise HTTPException(status_code=409, detail="This recurring payment is not due or was already confirmed")
    if rec.end_date and paid_date > rec.end_date:
        raise HTTPException(status_code=400, detail="Recurring transaction has ended")
    if paid_date > datetime.now(IST).date():
        raise HTTPException(status_code=400, detail="Payment date cannot be in the future")

    if rec.bank_account_id:
        await post_bank_transaction(
            db=db, user_id=current_user.id, bank_account_id=rec.bank_account_id,
            tx_date=paid_date, direction="debit", amount=rec.amount,
            category_tag=f"recurring_{rec.tx_kind}", reference_type="recurring", reference_id=rec.id,
            description=f"Confirmed recurring: {rec.title}",
        )
    elif rec.credit_card_id:
        await post_credit_card_charge(
            db=db, user_id=current_user.id, credit_card_id=rec.credit_card_id,
            tx_date=paid_date, amount=rec.amount,
            reference_type="recurring", reference_id=rec.id,
            description=f"Confirmed recurring: {rec.title}",
        )

    rec.last_confirmed_date = paid_date
    increments = {
        "daily": relativedelta(days=1),
        "weekly": relativedelta(weeks=1),
        "monthly": relativedelta(months=1),
        "quarterly": relativedelta(months=3),
        "yearly": relativedelta(years=1),
    }
    next_due = rec.next_due_date
    while next_due <= paid_date:
        next_due += increments[rec.frequency]
    rec.next_due_date = next_due
    return rec


@router.get("/calendar")
async def get_financial_calendar(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    events = (await db.execute(select(FinancialCalendarEvent).where(FinancialCalendarEvent.user_id == current_user.id).order_by(FinancialCalendarEvent.event_date.asc()))).scalars().all()
    recs = (await db.execute(select(RecurringTransaction).where(RecurringTransaction.user_id == current_user.id, RecurringTransaction.is_paused.is_(False)))).scalars().all()
    today = datetime.now(IST).date()
    combined = [
        {"title": e.title, "event_type": e.event_type, "event_date": e.event_date, "amount": e.amount, "status": e.status}
        for e in events
    ]
    for r in recs:
        combined.append({
            "title": r.title,
            "event_type": f"{r.tx_kind}_due",
            "event_date": r.next_due_date,
            "amount": r.amount,
            "status": "overdue" if r.next_due_date < today else "upcoming",
        })
    return sorted(combined, key=lambda x: x["event_date"])


@router.get("/tax")
async def list_tax_records(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(TaxRecord).where(TaxRecord.user_id == current_user.id))
    records = res.scalars().all()
    out = []
    for r in records:
        est = calculate_indian_income_tax(
            r.salary_income, r.other_income, r.stcg_amount, r.ltcg_amount,
            r.deductions_80c, r.deductions_80ccd1b, r.other_deductions, r.regime,
        )
        out.append({"record": r, "estimate": est})
    return out


@router.post("/tax")
async def upsert_tax_record(payload: TaxRecordUpsert, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(
        select(TaxRecord).where(TaxRecord.user_id == current_user.id, TaxRecord.financial_year == payload.financial_year)
    )
    rec = res.scalar_one_or_none()
    if rec:
        for k, v in payload.model_dump().items():
            setattr(rec, k, v)
    else:
        rec = TaxRecord(user_id=current_user.id, **payload.model_dump())
        db.add(rec)
    await db.flush()
    est = calculate_indian_income_tax(
        rec.salary_income, rec.other_income, rec.stcg_amount, rec.ltcg_amount,
        rec.deductions_80c, rec.deductions_80ccd1b, rec.other_deductions, rec.regime,
    )
    return {"record": rec, "estimate": est}


@router.get("/exports/expenses.csv")
async def export_expenses_csv(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    exps = (await db.execute(select(Expense).where(Expense.user_id == current_user.id, Expense.is_archived.is_(False)))).scalars().all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Date", "Description", "Category", "Subcategory", "Payment Method", "Total Paid", "Personal", "Friends Share", "Recovered"])
    for e in exps:
        writer.writerow([e.transaction_date, e.description, e.category, e.subcategory or "", e.payment_method, e.total_amount_paid, e.personal_expense, e.amount_spent_for_friends, e.amount_recovered])
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=expenses.csv"})


@router.get("/exports/expenses.xlsx")
async def export_expenses_xlsx(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    expenses = (await db.execute(select(Expense).where(
        Expense.user_id == current_user.id, Expense.is_archived.is_(False),
    ).order_by(Expense.transaction_date.asc(), Expense.id.asc()))).scalars().all()
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Expenses"
    headers = ["Date", "Description", "Category", "Subcategory", "Payment Method", "Total Paid", "Personal", "Friends Share", "Recovered"]
    sheet.append(headers)
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1E3A5F")
    for item in expenses:
        sheet.append([
            item.transaction_date.isoformat(), item.description, item.category, item.subcategory or "",
            item.payment_method, float(item.total_amount_paid), float(item.personal_expense),
            float(item.amount_spent_for_friends), float(item.amount_recovered),
        ])
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for col, width in {"A": 14, "B": 34, "C": 20, "D": 20, "E": 18, "F": 16, "G": 16, "H": 16, "I": 16}.items():
        sheet.column_dimensions[col].width = width
    stream = io.BytesIO()
    workbook.save(stream)
    stream.seek(0)
    return StreamingResponse(
        stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=expenses.xlsx"},
    )


@router.get("/exports/expenses.pdf")
async def export_expenses_pdf(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    expenses = (await db.execute(select(Expense).where(
        Expense.user_id == current_user.id, Expense.is_archived.is_(False),
    ).order_by(Expense.transaction_date.asc(), Expense.id.asc()))).scalars().all()
    stream = io.BytesIO()
    document = SimpleDocTemplate(stream, pagesize=landscape(letter), title="Personal Finance Expense Report")
    rows = [["Date", "Description", "Category", "Payment", "Total paid (INR)", "Personal (INR)", "Friends (INR)", "Recovered (INR)"]]
    for item in expenses:
        rows.append([
            item.transaction_date.isoformat(), item.description[:70], item.category, item.payment_method,
            f"{item.total_amount_paid:,.2f}", f"{item.personal_expense:,.2f}",
            f"{item.amount_spent_for_friends:,.2f}", f"{item.amount_recovered:,.2f}",
        ])
    table = Table(rows, repeatRows=1, colWidths=[65, 175, 85, 65, 90, 90, 90, 90])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a5f")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    document.build([table])
    stream.seek(0)
    return StreamingResponse(stream, media_type="application/pdf", headers={"Content-Disposition": "attachment; filename=expenses.pdf"})


@router.post("/imports/expenses-csv")
async def import_expenses_csv(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """CSV import with duplicate detection based on (date, total_amount_paid, description)."""
    content = (await file.read()).decode("utf-8", errors="ignore")
    reader = csv.DictReader(io.StringIO(content))
    existing = (await db.execute(select(Expense).where(Expense.user_id == current_user.id))).scalars().all()
    seen = {(str(e.transaction_date), str(e.total_amount_paid), e.description.strip().lower()) for e in existing}

    imported, skipped = 0, 0
    skipped_invalid = 0
    for row in reader:
        if not isinstance(row, dict):
            skipped_invalid += 1
            continue
        try:
            tx_date_str = (row.get("Date") or row.get("date") or "").strip()
            amt_str = (row.get("Amount") or row.get("Total Paid") or row.get("amount") or "").strip()
            desc = (row.get("Description") or row.get("description") or "").strip()
            if not tx_date_str or not amt_str or not desc:
                skipped_invalid += 1
                continue
            tx_date = date.fromisoformat(tx_date_str)
            amt = to_decimal(amt_str)
            if amt <= 0:
                skipped_invalid += 1
                continue
        except (AttributeError, TypeError, ValueError, ArithmeticError):
            skipped_invalid += 1
            continue
        sig = (str(tx_date), str(amt), desc.lower())
        if sig in seen:
            skipped += 1
            continue
        seen.add(sig)
        db.add(Expense(
            user_id=current_user.id,
            transaction_date=tx_date,
            financial_year=get_indian_fy(tx_date),
            total_amount_paid=amt,
            description=desc,
            expense_type=row.get("Type") or "Miscellaneous",
            category=row.get("Category") or "Miscellaneous",
            payment_method=row.get("Payment Method") or "upi",
            personal_expense=amt,
        ))
        imported += 1
    await db.flush()
    return {"imported": imported, "skipped_duplicates": skipped, "skipped_invalid": skipped_invalid}


@router.get("/audit-logs")
async def list_audit_logs(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(AuditLog).where(AuditLog.user_id == current_user.id).order_by(AuditLog.created_at.desc()).limit(100))
    return res.scalars().all()


@router.get("/notifications")
async def list_notifications(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(Notification).where(Notification.user_id == current_user.id).order_by(Notification.created_at.desc()).limit(50))
    return res.scalars().all()
