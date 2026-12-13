from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_indian_fy, to_decimal
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.expenses import Expense, ExpenseCategory, ExpenseOption, ExpenseSplit, Friend
from app.models.user import User
from app.schemas.finance import ExpenseCreate, ExpenseOptionCreate, ExpenseRecoverInput, FriendCreate
from app.services.accounting import post_bank_transaction, post_credit_card_charge, record_audit, reverse_linked_transactions

router = APIRouter(prefix="/expenses", tags=["Expenses & Splitting"])


@router.get("/options")
async def list_expense_options(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ExpenseOption)
        .where(ExpenseOption.user_id == current_user.id)
        .order_by(ExpenseOption.option_type, ExpenseOption.parent_value, ExpenseOption.value)
    )
    return [
        {
            "id": option.id,
            "option_type": option.option_type,
            "value": option.value,
            "parent_value": option.parent_value or None,
        }
        for option in result.scalars().all()
    ]


@router.post("/options", status_code=status.HTTP_201_CREATED)
async def create_expense_option(
    payload: ExpenseOptionCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    max_lengths = {"expense_type": 60, "category": 80, "payment_method": 40}
    if len(payload.value) > max_lengths[payload.option_type]:
        raise HTTPException(status_code=422, detail=f"{payload.option_type.replace('_', ' ').title()} is too long")

    parent_value = payload.parent_value if payload.option_type == "category" else ""
    duplicate_query = select(ExpenseOption.id).where(
        ExpenseOption.user_id == current_user.id,
        ExpenseOption.option_type == payload.option_type,
        func.lower(ExpenseOption.value) == payload.value.lower(),
        ExpenseOption.parent_value == parent_value,
    )
    if (await db.execute(duplicate_query)).scalar_one_or_none() is not None:
        raise HTTPException(status_code=409, detail="That option already exists")

    option = ExpenseOption(
        user_id=current_user.id,
        option_type=payload.option_type,
        value=payload.value,
        parent_value=parent_value,
    )
    db.add(option)
    await db.flush()
    return {
        "id": option.id,
        "option_type": option.option_type,
        "value": option.value,
        "parent_value": option.parent_value or None,
    }


@router.get("/categories")
async def list_categories(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(ExpenseCategory).where(
            (ExpenseCategory.user_id == current_user.id) | (ExpenseCategory.user_id.is_(None))
        )
    )
    return res.scalars().all()


@router.post("/categories", status_code=status.HTTP_201_CREATED)
async def create_custom_category(
    name: str,
    subcategory: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cat = ExpenseCategory(user_id=current_user.id, name=name, subcategory=subcategory, is_custom=True)
    db.add(cat)
    await db.flush()
    return cat


@router.get("/friends")
async def list_friends(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    friends_res = await db.execute(select(Friend).where(Friend.user_id == current_user.id))
    friends = friends_res.scalars().all()

    splits_res = await db.execute(
        select(ExpenseSplit)
        .join(Expense, Expense.id == ExpenseSplit.expense_id)
        .where(ExpenseSplit.user_id == current_user.id, Expense.is_archived.is_(False))
    )
    splits = splits_res.scalars().all()

    balances = {}
    for s in splits:
        pending = to_decimal(s.share_amount - s.recovered_amount)
        balances[s.friend_id] = to_decimal(balances.get(s.friend_id, Decimal("0.00")) + pending)

    return [
        {
            "id": f.id,
            "name": f.name,
            "contact": f.contact,
            "pending_recovery": balances.get(f.id, Decimal("0.00")),
        }
        for f in friends
    ]


@router.post("/friends", status_code=status.HTTP_201_CREATED)
async def create_friend(
    payload: FriendCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    f = Friend(user_id=current_user.id, name=payload.name, contact=payload.contact)
    db.add(f)
    await db.flush()
    return f


@router.get("")
async def list_expenses(
    fy: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Expense).where(Expense.user_id == current_user.id, Expense.is_archived.is_(False))
    if fy:
        stmt = stmt.where(Expense.financial_year == fy)
    if category:
        stmt = stmt.where(Expense.category == category)
    stmt = stmt.order_by(Expense.transaction_date.desc(), Expense.id.desc())
    res = await db.execute(stmt)
    return res.scalars().all()


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_expense(
    payload: ExpenseCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if payload.client_tx_id:
        dup = await db.execute(select(Expense).where(
            Expense.client_tx_id == payload.client_tx_id,
            Expense.user_id == current_user.id,
        ))
        existing = dup.scalar_one_or_none()
        if existing:
            return existing

    total_paid = to_decimal(payload.total_amount_paid)
    friends_amt = to_decimal(payload.amount_spent_for_friends)
    personal = (
        to_decimal(payload.personal_expense)
        if payload.personal_expense is not None
        else to_decimal(total_paid - friends_amt)
    )
    if personal < Decimal("0.00"):
        raise HTTPException(status_code=400, detail="Personal expense cannot be negative")

    recovered = to_decimal(payload.amount_recovered)
    if friends_amt > total_paid:
        raise HTTPException(status_code=400, detail="Friends' share cannot exceed the total paid")
    if to_decimal(personal + friends_amt) != total_paid:
        raise HTTPException(status_code=400, detail="Personal and friends' shares must equal the total paid")
    if recovered > friends_amt:
        raise HTTPException(status_code=400, detail="Recovered amount cannot exceed friends' share")
    if payload.splits and recovered > Decimal("0.00"):
        raise HTTPException(status_code=400, detail="Record friend recoveries after creating the expense split")
    if payload.splits and sum((to_decimal(sp.share_amount) for sp in payload.splits), Decimal("0.00")) != friends_amt:
        raise HTTPException(status_code=400, detail="Friend splits must sum to the friends' share")
    if payload.splits:
        friend_ids = {sp.friend_id for sp in payload.splits}
        friends_res = await db.execute(select(Friend.id).where(Friend.user_id == current_user.id, Friend.id.in_(friend_ids)))
        if set(friends_res.scalars().all()) != friend_ids:
            raise HTTPException(status_code=404, detail="One or more friends were not found")
    recoverable = to_decimal(max(Decimal("0.00"), friends_amt - recovered))

    exp = Expense(
        user_id=current_user.id,
        transaction_date=payload.transaction_date,
        financial_year=get_indian_fy(payload.transaction_date),
        total_amount_paid=total_paid,
        description=payload.description,
        expense_type=payload.expense_type,
        category=payload.category,
        subcategory=payload.subcategory,
        payment_method=payload.payment_method,
        bank_account_id=payload.bank_account_id,
        credit_card_id=payload.credit_card_id,
        amount_spent_for_friends=friends_amt,
        personal_expense=personal,
        amount_recoverable=recoverable,
        amount_recovered=recovered,
        remarks=payload.remarks,
        client_tx_id=payload.client_tx_id,
    )
    db.add(exp)
    await db.flush()

    for sp in payload.splits:
        db.add(
            ExpenseSplit(
                user_id=current_user.id,
                expense_id=exp.id,
                friend_id=sp.friend_id,
                share_amount=to_decimal(sp.share_amount),
            )
        )

    if payload.payment_method == "credit_card":
        if not payload.credit_card_id:
            raise HTTPException(status_code=400, detail="credit_card_id is required for credit card expenses")
        await post_credit_card_charge(
            db=db,
            user_id=current_user.id,
            credit_card_id=payload.credit_card_id,
            tx_date=payload.transaction_date,
            amount=total_paid,
            reference_type="expense",
            reference_id=exp.id,
            description=f"{payload.category}: {payload.description}",
            client_tx_id=payload.client_tx_id,
        )
    elif payload.bank_account_id is not None:
        await post_bank_transaction(
            db=db,
            user_id=current_user.id,
            bank_account_id=payload.bank_account_id,
            tx_date=payload.transaction_date,
            direction="debit",
            amount=total_paid,
            category_tag="expense",
            reference_type="expense",
            reference_id=exp.id,
            description=f"{payload.category}: {payload.description}",
            client_tx_id=payload.client_tx_id,
        )

    await record_audit(db, current_user.id, "expense", exp.id, "create", f"Expense ₹{total_paid} ({payload.category})")
    return exp


@router.put("/{expense_id}")
async def update_expense(
    expense_id: int,
    payload: ExpenseCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Expense).where(
            Expense.id == expense_id,
            Expense.user_id == current_user.id,
            Expense.is_archived.is_(False),
        ).with_for_update()
    )
    exp = result.scalar_one_or_none()
    if not exp:
        raise HTTPException(status_code=404, detail="Expense not found")

    total_paid = to_decimal(payload.total_amount_paid)
    others_share = to_decimal(payload.amount_spent_for_friends)
    personal = to_decimal(payload.personal_expense if payload.personal_expense is not None else total_paid - others_share)
    recovered = to_decimal(exp.amount_recovered)
    old_splits_result = await db.execute(
        select(ExpenseSplit).where(ExpenseSplit.expense_id == exp.id, ExpenseSplit.user_id == current_user.id)
    )
    old_splits = old_splits_result.scalars().all()
    if personal < Decimal("0.00") or others_share < recovered or personal + others_share != total_paid:
        raise HTTPException(status_code=400, detail="Personal and others' shares must be non-negative and add up to total paid")
    if payload.splits and sum((to_decimal(split.share_amount) for split in payload.splits), Decimal("0.00")) != others_share:
        raise HTTPException(status_code=400, detail="Friend splits must add up to others' share")
    if payload.splits:
        friend_ids = {split.friend_id for split in payload.splits}
        owned = await db.execute(select(Friend.id).where(Friend.user_id == current_user.id, Friend.id.in_(friend_ids)))
        if set(owned.scalars().all()) != friend_ids:
            raise HTTPException(status_code=404, detail="One or more friends were not found")
        old_by_friend = {split.friend_id: split for split in old_splits}
        for split in payload.splits:
            old = old_by_friend.get(split.friend_id)
            if old and to_decimal(split.share_amount) < old.recovered_amount:
                raise HTTPException(status_code=409, detail="A friend's share cannot be reduced below the amount already recovered")
        removed_with_recovery = [split for split in old_splits if split.recovered_amount > 0 and split.friend_id not in friend_ids]
        if removed_with_recovery:
            raise HTTPException(status_code=409, detail="A friend with a recorded recovery cannot be removed from the split")
    elif old_splits and others_share != exp.amount_spent_for_friends:
        raise HTTPException(status_code=409, detail="Update the friend splits along with others' share")
    if payload.payment_method == "credit_card" and not payload.credit_card_id:
        raise HTTPException(status_code=400, detail="credit_card_id is required for credit card expenses")

    previous = {"total_amount_paid": str(exp.total_amount_paid), "personal_expense": str(exp.personal_expense), "category": exp.category}
    await reverse_linked_transactions(
        db, current_user.id, "expense", exp.id, "expense_correction", f"Correction for edited expense {exp.description}"
    )
    exp.transaction_date = payload.transaction_date
    exp.financial_year = get_indian_fy(payload.transaction_date)
    exp.total_amount_paid = total_paid
    exp.description = payload.description
    exp.expense_type = payload.expense_type
    exp.category = payload.category
    exp.subcategory = payload.subcategory
    exp.payment_method = payload.payment_method
    exp.bank_account_id = payload.bank_account_id
    exp.credit_card_id = payload.credit_card_id
    exp.amount_spent_for_friends = others_share
    exp.personal_expense = personal
    exp.amount_recoverable = to_decimal(others_share - recovered)
    exp.remarks = payload.remarks

    if payload.splits:
        await db.execute(ExpenseSplit.__table__.delete().where(
            ExpenseSplit.expense_id == exp.id, ExpenseSplit.user_id == current_user.id
        ))
        old_by_friend = {split.friend_id: split for split in old_splits}
        for split in payload.splits:
            old = old_by_friend.get(split.friend_id)
            recovered_amount = old.recovered_amount if old else Decimal("0.00")
            db.add(ExpenseSplit(
                user_id=current_user.id,
                expense_id=exp.id,
                friend_id=split.friend_id,
                share_amount=to_decimal(split.share_amount),
                recovered_amount=recovered_amount,
                settled_at=old.settled_at if old else None,
            ))

    if payload.payment_method == "credit_card":
        await post_credit_card_charge(
            db, current_user.id, payload.credit_card_id, payload.transaction_date, total_paid,
            "expense", exp.id, f"{payload.category}: {payload.description}",
        )
    elif payload.bank_account_id is not None:
        await post_bank_transaction(
            db, current_user.id, payload.bank_account_id, payload.transaction_date, "debit", total_paid,
            "expense", "expense", exp.id, f"{payload.category}: {payload.description}",
        )
    await record_audit(db, current_user.id, "expense", exp.id, "edit", "Updated expense", before_state=previous)
    return exp


@router.delete("/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_expense(
    expense_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Expense).where(
            Expense.id == expense_id,
            Expense.user_id == current_user.id,
            Expense.is_archived.is_(False),
        ).with_for_update()
    )
    exp = result.scalar_one_or_none()
    if not exp:
        raise HTTPException(status_code=404, detail="Expense not found")
    if exp.amount_recovered > Decimal("0.00"):
        raise HTTPException(status_code=409, detail="An expense with recorded recoveries cannot be deleted")
    await reverse_linked_transactions(
        db, current_user.id, "expense", exp.id, "expense_correction", f"Correction for deleted expense {exp.description}"
    )
    exp.is_archived = True
    exp.archived_at = datetime.now(timezone.utc)
    await record_audit(db, current_user.id, "expense", exp.id, "delete", "Archived expense and reversed balance entries")


@router.post("/{expense_id}/recover")
async def recover_friend_expense(
    expense_id: int,
    payload: ExpenseRecoverInput,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(Expense).where(Expense.id == expense_id, Expense.user_id == current_user.id).with_for_update())
    exp = res.scalar_one_or_none()
    if not exp:
        raise HTTPException(status_code=404, detail="Expense not found")

    rec_amt = to_decimal(payload.amount_recovered)
    if rec_amt > exp.amount_recoverable:
        raise HTTPException(status_code=400, detail="Recovery exceeds the remaining amount owed")
    if not payload.friend_id and exp.amount_spent_for_friends and (await db.execute(
        select(ExpenseSplit.id).where(ExpenseSplit.expense_id == exp.id, ExpenseSplit.user_id == current_user.id)
    )).scalar_one_or_none() is not None:
        raise HTTPException(status_code=400, detail="Choose the friend whose share is being recovered")
    split = None
    if payload.friend_id:
        sp_res = await db.execute(
            select(ExpenseSplit).where(
                ExpenseSplit.expense_id == exp.id,
                ExpenseSplit.friend_id == payload.friend_id,
                ExpenseSplit.user_id == current_user.id,
            )
        )
        split = sp_res.scalar_one_or_none()
        if not split:
            raise HTTPException(status_code=404, detail="Friend split not found")
        if rec_amt > split.share_amount - split.recovered_amount:
            raise HTTPException(status_code=400, detail="Recovery exceeds this friend's remaining share")
    exp.amount_recovered = to_decimal(exp.amount_recovered + rec_amt)
    exp.amount_recoverable = to_decimal(max(Decimal("0.00"), exp.amount_spent_for_friends - exp.amount_recovered))

    if split:
        split.recovered_amount = to_decimal(split.recovered_amount + rec_amt)
        if split.recovered_amount >= split.share_amount:
            split.settled_at = payload.recovery_date

    if payload.bank_account_id:
        await post_bank_transaction(
            db=db,
            user_id=current_user.id,
            bank_account_id=payload.bank_account_id,
            tx_date=payload.recovery_date,
            direction="credit",
            amount=rec_amt,
            category_tag="friend_recovery",
            reference_type="expense",
            reference_id=exp.id,
            description=f"Friend recovery for {exp.description}",
        )

    await record_audit(db, current_user.id, "expense", exp.id, "recovery", f"Recorded friend recovery of ₹{rec_amt}")

    return exp

