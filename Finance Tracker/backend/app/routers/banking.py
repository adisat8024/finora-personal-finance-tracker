from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_indian_fy, to_decimal
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.banking import (
    AccountBalanceAdjustment,
    AccountTransaction,
    BankAccount,
    Income,
    MonthlySummary,
)
from app.models.user import User
from app.schemas.finance import (
    BankAccountAdjustment,
    BankAccountCreate,
    BankAccountUpdate,
    IncomeCreate,
    MonthlySummaryUpsert,
)
from app.services.accounting import post_bank_transaction, record_audit, record_income_event, reverse_linked_transactions

router = APIRouter(tags=["Banking, Income & Monthly Summary"])


@router.get("/bank-accounts")
async def list_bank_accounts(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(BankAccount)
        .where(BankAccount.user_id == current_user.id, BankAccount.is_archived.is_(False))
        .order_by(BankAccount.bank_name, BankAccount.account_nickname)
    )
    return res.scalars().all()


@router.post("/bank-accounts", status_code=status.HTTP_201_CREATED)
async def create_bank_account(
    payload: BankAccountCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    opening = to_decimal(payload.opening_balance)
    acc = BankAccount(
        user_id=current_user.id,
        bank_name=payload.bank_name,
        account_nickname=payload.account_nickname,
        account_type=payload.account_type,
        opening_balance=opening,
        current_balance=opening,
        is_emergency_accessible=payload.is_emergency_accessible,
    )
    db.add(acc)
    await db.flush()
    await record_audit(db, current_user.id, "bank_account", acc.id, "create", f"Created {acc.bank_name} - {acc.account_nickname}")
    return acc


@router.put("/bank-accounts/{account_id}")
async def update_bank_account(
    account_id: int,
    payload: BankAccountUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(BankAccount).where(
        BankAccount.id == account_id,
        BankAccount.user_id == current_user.id,
        BankAccount.is_archived.is_(False),
    ).with_for_update())
    account = result.scalar_one_or_none()
    if not account:
        raise HTTPException(status_code=404, detail="Bank account not found")
    before = {"bank_name": account.bank_name, "account_nickname": account.account_nickname, "account_type": account.account_type}
    account.bank_name = payload.bank_name
    account.account_nickname = payload.account_nickname
    account.account_type = payload.account_type
    account.is_emergency_accessible = payload.is_emergency_accessible
    await record_audit(db, current_user.id, "bank_account", account.id, "edit", "Updated bank account details", before_state=before)
    return account


@router.delete("/bank-accounts/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_bank_account(
    account_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(BankAccount).where(
        BankAccount.id == account_id,
        BankAccount.user_id == current_user.id,
        BankAccount.is_archived.is_(False),
    ).with_for_update())
    account = result.scalar_one_or_none()
    if not account:
        raise HTTPException(status_code=404, detail="Bank account not found")
    account.is_archived = True
    account.archived_at = datetime.now(timezone.utc)
    await record_audit(db, current_user.id, "bank_account", account.id, "delete", "Archived bank account; transactions retained")


@router.post("/bank-accounts/{account_id}/adjust")
async def adjust_bank_balance(
    account_id: int,
    payload: BankAccountAdjustment,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(BankAccount).where(BankAccount.id == account_id, BankAccount.user_id == current_user.id)
    )
    acc = res.scalar_one_or_none()
    if not acc:
        raise HTTPException(status_code=404, detail="Bank account not found")

    prev = acc.current_balance
    new_bal = to_decimal(payload.new_balance)
    delta = to_decimal(new_bal - prev)

    adj = AccountBalanceAdjustment(
        user_id=current_user.id,
        bank_account_id=acc.id,
        adjustment_date=payload.adjustment_date,
        previous_balance=prev,
        new_balance=new_bal,
        delta=delta,
        reason=payload.reason,
    )
    db.add(adj)
    await db.flush()

    if delta != Decimal("0.00"):
        await post_bank_transaction(
            db=db,
            user_id=current_user.id,
            bank_account_id=acc.id,
            tx_date=payload.adjustment_date,
            direction="credit" if delta > Decimal("0.00") else "debit",
            amount=abs(delta),
            category_tag="adjustment",
            reference_type="balance_adjustment",
            reference_id=adj.id,
            description=f"Manual adjustment: {payload.reason}",
        )

    await record_audit(
        db,
        current_user.id,
        "bank_account",
        acc.id,
        "adjust",
        f"Adjusted balance from {prev} to {new_bal}: {payload.reason}",
        before_state={"balance": str(prev)},
        after_state={"balance": str(new_bal)},
    )
    return {"account": acc, "adjustment": adj}


@router.get("/bank-accounts/{account_id}/transactions")
async def get_account_transactions(
    account_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(AccountTransaction)
        .where(
            AccountTransaction.user_id == current_user.id,
            AccountTransaction.bank_account_id == account_id,
        )
        .order_by(AccountTransaction.transaction_date.desc(), AccountTransaction.id.desc())
    )
    return res.scalars().all()


@router.get("/income")
async def list_income(
    fy: Optional[str] = Query(default=None),
    income_type: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Income).where(Income.user_id == current_user.id, Income.is_archived.is_(False))
    if fy:
        stmt = stmt.where(Income.financial_year == fy)
    if income_type:
        stmt = stmt.where(Income.income_type == income_type)
    stmt = stmt.order_by(Income.income_date.desc(), Income.id.desc())
    res = await db.execute(stmt)
    return res.scalars().all()


@router.post("/income", status_code=status.HTTP_201_CREATED)
async def create_income(
    payload: IncomeCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    inc = await record_income_event(
        db=db,
        user_id=current_user.id,
        income_type=payload.income_type,
        source=payload.source,
        amount=payload.amount,
        tds=payload.tds,
        income_date=payload.income_date,
        status_val=payload.status,
        bank_account_id=payload.bank_account_id,
        remarks=payload.remarks,
    )
    await record_audit(db, current_user.id, "income", inc.id, "create", f"Recorded {inc.income_type} ₹{inc.amount}")
    return inc


@router.put("/income/{income_id}")
async def update_income(
    income_id: int,
    payload: IncomeCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Income).where(
            Income.id == income_id,
            Income.user_id == current_user.id,
            Income.is_archived.is_(False),
        ).with_for_update()
    )
    income = result.scalar_one_or_none()
    if not income:
        raise HTTPException(status_code=404, detail="Income record not found")
    if income.reference_type not in (None, "income"):
        raise HTTPException(status_code=409, detail="This income was generated by another module and cannot be edited here")

    before = {"amount": str(income.amount), "tds": str(income.tds), "status": income.status, "source": income.source}
    old_interest = to_decimal(income.amount - income.tds) if income.income_type == "bank_interest" and income.status == "received" else Decimal("0.00")
    await reverse_linked_transactions(db, current_user.id, "income", income.id, "income_correction", f"Correction for edited income {income.source}")
    if old_interest and income.bank_account_id:
        bank_result = await db.execute(select(BankAccount).where(BankAccount.id == income.bank_account_id, BankAccount.user_id == current_user.id).with_for_update())
        bank = bank_result.scalar_one_or_none()
        if bank:
            bank.interest_received = to_decimal(max(Decimal("0.00"), bank.interest_received - old_interest))

    income.income_type = payload.income_type
    income.source = payload.source
    income.amount = to_decimal(payload.amount)
    income.tds = to_decimal(payload.tds)
    income.income_date = payload.income_date
    income.financial_year = get_indian_fy(payload.income_date)
    income.status = payload.status
    income.bank_account_id = payload.bank_account_id
    income.remarks = payload.remarks

    if payload.status == "received" and payload.bank_account_id:
        net_amount = to_decimal(payload.amount - payload.tds)
        if net_amount > Decimal("0.00"):
            await post_bank_transaction(
                db, current_user.id, payload.bank_account_id, payload.income_date, "credit", net_amount,
                payload.income_type, "income", income.id, f"{payload.income_type.replace('_', ' ').title()}: {payload.source}",
            )
        if payload.income_type == "bank_interest":
            bank_result = await db.execute(select(BankAccount).where(BankAccount.id == payload.bank_account_id, BankAccount.user_id == current_user.id))
            bank = bank_result.scalar_one_or_none()
            if bank:
                bank.interest_received = to_decimal(bank.interest_received + net_amount)
    await record_audit(db, current_user.id, "income", income.id, "edit", "Updated income", before_state=before)
    return income


@router.delete("/income/{income_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_income(
    income_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Income).where(
            Income.id == income_id,
            Income.user_id == current_user.id,
            Income.is_archived.is_(False),
        ).with_for_update()
    )
    income = result.scalar_one_or_none()
    if not income:
        raise HTTPException(status_code=404, detail="Income record not found")
    if income.reference_type not in (None, "income"):
        raise HTTPException(status_code=409, detail="This income was generated by another module and cannot be deleted here")
    await reverse_linked_transactions(db, current_user.id, "income", income.id, "income_correction", f"Correction for deleted income {income.source}")
    if income.income_type == "bank_interest" and income.status == "received" and income.bank_account_id:
        bank_result = await db.execute(select(BankAccount).where(BankAccount.id == income.bank_account_id, BankAccount.user_id == current_user.id).with_for_update())
        bank = bank_result.scalar_one_or_none()
        if bank:
            net_amount = to_decimal(income.amount - income.tds)
            bank.interest_received = to_decimal(max(Decimal("0.00"), bank.interest_received - net_amount))
    income.is_archived = True
    income.archived_at = datetime.now(timezone.utc)
    await record_audit(db, current_user.id, "income", income.id, "delete", "Archived income and reversed linked balance entries")


@router.get("/monthly-summary")
async def list_monthly_summaries(
    fy: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Module 3: Strictly returns manual entries with NO calculated savings or remaining balance."""
    stmt = select(MonthlySummary).where(MonthlySummary.user_id == current_user.id)
    if fy:
        stmt = stmt.where(MonthlySummary.financial_year == fy)
    stmt = stmt.order_by(MonthlySummary.month_key.desc())
    res = await db.execute(stmt)
    return res.scalars().all()


@router.post("/monthly-summary")
async def upsert_monthly_summary(
    payload: MonthlySummaryUpsert,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    year, month = map(int, payload.month_key.split("-"))
    from datetime import date
    fy = get_indian_fy(date(year, month, 1))

    res = await db.execute(
        select(MonthlySummary).where(
            MonthlySummary.user_id == current_user.id,
            MonthlySummary.month_key == payload.month_key,
        )
    )
    entry = res.scalar_one_or_none()
    if entry:
        entry.salary = to_decimal(payload.salary)
        entry.total_expenses = to_decimal(payload.total_expenses)
        entry.additional_income = to_decimal(payload.additional_income)
        entry.remarks = payload.remarks
        entry.financial_year = fy
    else:
        entry = MonthlySummary(
            user_id=current_user.id,
            month_key=payload.month_key,
            financial_year=fy,
            salary=to_decimal(payload.salary),
            total_expenses=to_decimal(payload.total_expenses),
            additional_income=to_decimal(payload.additional_income),
            remarks=payload.remarks,
        )
        db.add(entry)
    await db.flush()
    return entry

