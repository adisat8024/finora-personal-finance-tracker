"""Central Financial Accounting Layer.

Connects Bank Accounts, Expenses, Credit Cards, Liabilities, and Investments
through a single double-entry-inspired ledger (`AccountTransaction`) and `AuditLog`
to prevent double-counting and preserve full historical auditability.
"""
from datetime import date, datetime, timezone
from decimal import Decimal
import json
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import IST, get_indian_fy, to_decimal
from app.models.banking import AccountTransaction, BankAccount, Income
from app.models.credit_liabilities import CreditCard, SharedCreditLimit
from app.models.user import AuditLog


async def record_audit(
    db: AsyncSession,
    user_id: int,
    entity_type: str,
    entity_id: int,
    action: str,
    summary: str,
    before_state: Optional[dict] = None,
    after_state: Optional[dict] = None,
) -> AuditLog:
    log = AuditLog(
        user_id=user_id,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        summary=summary,
        before_state=json.dumps(before_state, default=str) if before_state else None,
        after_state=json.dumps(after_state, default=str) if after_state else None,
        created_at=datetime.now(timezone.utc),
    )
    db.add(log)
    return log


async def post_bank_transaction(
    db: AsyncSession,
    user_id: int,
    bank_account_id: int,
    tx_date: date,
    direction: str,
    amount: Decimal,
    category_tag: str,
    reference_type: str,
    reference_id: int,
    description: str,
    client_tx_id: Optional[str] = None,
) -> AccountTransaction:
    amt = to_decimal(amount)
    if amt <= Decimal("0.00"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Transaction amount must be positive")

    result = await db.execute(
        select(BankAccount).where(
            BankAccount.id == bank_account_id,
            BankAccount.user_id == user_id,
            BankAccount.is_archived.is_(False),
        ).with_for_update()
    )
    account = result.scalar_one_or_none()
    if not account:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bank account not found")

    if direction == "credit":
        account.current_balance = to_decimal(account.current_balance + amt)
        account.total_credits = to_decimal(account.total_credits + amt)
    elif direction == "debit":
        account.current_balance = to_decimal(account.current_balance - amt)
        account.total_debits = to_decimal(account.total_debits + amt)
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid transaction direction")

    tx = AccountTransaction(
        user_id=user_id,
        bank_account_id=bank_account_id,
        transaction_date=tx_date,
        direction=direction,
        amount=amt,
        category_tag=category_tag,
        reference_type=reference_type,
        reference_id=reference_id,
        description=description[:300],
        client_tx_id=client_tx_id,
        balance_after=account.current_balance,
    )
    db.add(tx)
    await db.flush()
    return tx


async def get_card_available_limit(db: AsyncSession, user_id: int, card: CreditCard, lock_pool: bool = False) -> Decimal:
    """Compute available limit respecting shared credit limit pools."""
    if card.shared_limit_id:
        pool_res = await db.execute(
            select(SharedCreditLimit).where(
                SharedCreditLimit.id == card.shared_limit_id,
                SharedCreditLimit.user_id == user_id,
            )
        )
        pool = pool_res.scalar_one_or_none()
        if pool:
            if lock_pool:
                locked_pool = await db.execute(
                    select(SharedCreditLimit).where(
                        SharedCreditLimit.id == pool.id,
                        SharedCreditLimit.user_id == user_id,
                    ).with_for_update()
                )
                pool = locked_pool.scalar_one()
            cards_res = await db.execute(
                select(CreditCard).where(
                    CreditCard.shared_limit_id == pool.id,
                    CreditCard.user_id == user_id,
                    CreditCard.is_archived.is_(False),
                )
            )
            total_outstanding = sum(
                (c.outstanding_amount for c in cards_res.scalars().all()),
                Decimal("0.00"),
            )
            return to_decimal(pool.total_limit - total_outstanding)
    return to_decimal(card.credit_limit - card.outstanding_amount)


async def post_credit_card_charge(
    db: AsyncSession,
    user_id: int,
    credit_card_id: int,
    tx_date: date,
    amount: Decimal,
    reference_type: str,
    reference_id: int,
    description: str,
    client_tx_id: Optional[str] = None,
) -> AccountTransaction:
    """Increase card outstanding without decreasing bank balance (prevents double-counting)."""
    amt = to_decimal(amount)
    if amt <= Decimal("0.00"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Charge amount must be positive")
    res = await db.execute(
        select(CreditCard).where(
            CreditCard.id == credit_card_id,
            CreditCard.user_id == user_id,
            CreditCard.is_archived.is_(False),
        ).with_for_update()
    )
    card = res.scalar_one_or_none()
    if not card:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Credit card not found")

    available = await get_card_available_limit(db, user_id, card, lock_pool=True)
    if amt > available:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Charge exceeds the available credit limit")

    card.outstanding_amount = to_decimal(card.outstanding_amount + amt)
    tx = AccountTransaction(
        user_id=user_id,
        credit_card_id=credit_card_id,
        transaction_date=tx_date,
        direction="debit",
        amount=amt,
        category_tag="cc_purchase",
        reference_type=reference_type,
        reference_id=reference_id,
        description=description[:300],
        client_tx_id=client_tx_id,
        balance_after=card.outstanding_amount,
    )
    db.add(tx)
    await db.flush()
    return tx


async def reverse_linked_transactions(
    db: AsyncSession,
    user_id: int,
    reference_type: str,
    reference_id: int,
    reversal_type: str,
    description: str,
) -> None:
    """Post balancing ledger entries for all prior entries linked to one record."""
    result = await db.execute(
        select(AccountTransaction).where(
            AccountTransaction.user_id == user_id,
            AccountTransaction.reference_id == reference_id,
            AccountTransaction.reference_type.in_((reference_type, reversal_type)),
        )
    )
    entries = result.scalars().all()
    bank_net: dict[int, Decimal] = {}
    card_net: dict[int, Decimal] = {}
    for entry in entries:
        signed_amount = entry.amount if entry.direction == "credit" else -entry.amount
        if entry.bank_account_id is not None:
            bank_net[entry.bank_account_id] = bank_net.get(entry.bank_account_id, Decimal("0.00")) + signed_amount
        if entry.credit_card_id is not None:
            signed_charge = entry.amount if entry.direction == "debit" else -entry.amount
            card_net[entry.credit_card_id] = card_net.get(entry.credit_card_id, Decimal("0.00")) + signed_charge

    for account_id, net_credit in bank_net.items():
        if net_credit == Decimal("0.00"):
            continue
        account_result = await db.execute(
            select(BankAccount).where(
                BankAccount.id == account_id,
                BankAccount.user_id == user_id,
            ).with_for_update()
        )
        account = account_result.scalar_one_or_none()
        if not account:
            raise HTTPException(status_code=409, detail="A linked bank account is unavailable for correction")
        reversal_direction = "debit" if net_credit > 0 else "credit"
        reversal_amount = abs(to_decimal(net_credit))
        account.current_balance = to_decimal(
            account.current_balance - net_credit
        )
        if reversal_direction == "credit":
            account.total_credits = to_decimal(account.total_credits + reversal_amount)
        else:
            account.total_debits = to_decimal(account.total_debits + reversal_amount)
        db.add(AccountTransaction(
            user_id=user_id,
            bank_account_id=account_id,
            transaction_date=datetime.now(IST).date(),
            direction=reversal_direction,
            amount=reversal_amount,
            category_tag="correction",
            reference_type=reversal_type,
            reference_id=reference_id,
            description=description[:300],
            balance_after=account.current_balance,
        ))

    for card_id, net_charge in card_net.items():
        if net_charge == Decimal("0.00"):
            continue
        card_result = await db.execute(
            select(CreditCard).where(
                CreditCard.id == card_id,
                CreditCard.user_id == user_id,
            ).with_for_update()
        )
        card = card_result.scalar_one_or_none()
        if not card:
            raise HTTPException(status_code=409, detail="A linked credit card is unavailable for correction")
        reversal_direction = "credit" if net_charge > 0 else "debit"
        reversal_amount = abs(to_decimal(net_charge))
        new_outstanding = to_decimal(card.outstanding_amount - net_charge)
        if new_outstanding < Decimal("0.00"):
            raise HTTPException(status_code=409, detail="Linked card balance cannot be corrected safely")
        card.outstanding_amount = new_outstanding
        db.add(AccountTransaction(
            user_id=user_id,
            credit_card_id=card_id,
            transaction_date=datetime.now(IST).date(),
            direction=reversal_direction,
            amount=reversal_amount,
            category_tag="correction",
            reference_type=reversal_type,
            reference_id=reference_id,
            description=description[:300],
            balance_after=new_outstanding,
        ))

    await db.flush()


async def record_income_event(
    db: AsyncSession,
    user_id: int,
    income_type: str,
    source: str,
    amount: Decimal,
    tds: Decimal,
    income_date: date,
    status_val: str = "received",
    bank_account_id: Optional[int] = None,
    remarks: Optional[str] = None,
    reference_type: Optional[str] = None,
    reference_id: Optional[int] = None,
) -> Income:
    amt = to_decimal(amount)
    tds_amt = to_decimal(tds)
    inc = Income(
        user_id=user_id,
        income_type=income_type,
        source=source,
        amount=amt,
        tds=tds_amt,
        income_date=income_date,
        financial_year=get_indian_fy(income_date),
        status=status_val,
        bank_account_id=bank_account_id,
        remarks=remarks,
        reference_type=reference_type,
        reference_id=reference_id,
    )
    db.add(inc)
    await db.flush()

    if status_val == "received" and bank_account_id is not None:
        net_credited = to_decimal(amt - tds_amt)
        if net_credited > Decimal("0.00"):
            await post_bank_transaction(
                db=db,
                user_id=user_id,
                bank_account_id=bank_account_id,
                tx_date=income_date,
                direction="credit",
                amount=net_credited,
                category_tag=income_type,
                reference_type=reference_type or "income",
                reference_id=reference_id or inc.id,
                description=f"{income_type.replace('_', ' ').title()}: {source}",
            )
        if income_type == "bank_interest":
            acc_res = await db.execute(select(BankAccount).where(BankAccount.id == bank_account_id))
            acc = acc_res.scalar_one_or_none()
            if acc:
                acc.interest_received = to_decimal(acc.interest_received + net_credited)

    return inc
