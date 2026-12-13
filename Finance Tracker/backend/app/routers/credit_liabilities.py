from datetime import datetime, timezone
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import to_decimal
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.credit_liabilities import (
    CreditCard,
    CreditCardPayment,
    CreditCardStatement,
    Liability,
    LoanInstallment,
    RewardPointLog,
    SharedCreditLimit,
)
from app.models.user import User
from app.schemas.finance import (
    CreditCardCreate,
    CreditCardPaymentCreate,
    CreditCardStatementCreate,
    CreditCardUpdate,
    InstallmentPayInput,
    LiabilityCreate,
    RewardPointUpdate,
    SharedLimitCreate,
)
from app.services.accounting import get_card_available_limit, post_bank_transaction, record_audit, record_income_event

router = APIRouter(tags=["Credit Cards & Liabilities"])


@router.get("/shared-limits")
async def list_shared_limits(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(SharedCreditLimit).where(SharedCreditLimit.user_id == current_user.id))
    return res.scalars().all()


@router.post("/shared-limits", status_code=status.HTTP_201_CREATED)
async def create_shared_limit(
    payload: SharedLimitCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pool = SharedCreditLimit(
        user_id=current_user.id,
        group_name=payload.group_name,
        total_limit=to_decimal(payload.total_limit),
    )
    db.add(pool)
    await db.flush()
    return pool


@router.get("/credit-cards")
async def list_credit_cards(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(
        select(CreditCard).where(CreditCard.user_id == current_user.id, CreditCard.is_archived.is_(False))
    )
    cards = res.scalars().all()
    output = []
    for c in cards:
        avail = await get_card_available_limit(db, current_user.id, c)
        effective_limit = c.credit_limit
        if c.shared_limit_id:
            pool_res = await db.execute(select(SharedCreditLimit).where(
                SharedCreditLimit.id == c.shared_limit_id,
                SharedCreditLimit.user_id == current_user.id,
            ))
            pool = pool_res.scalar_one_or_none()
            if pool:
                effective_limit = pool.total_limit
        utilized = to_decimal(effective_limit - avail)
        util = to_decimal((utilized / effective_limit) * Decimal("100")) if effective_limit > 0 else Decimal("0.00")
        output.append({
            "id": c.id,
            "bank_name": c.bank_name,
            "card_name": c.card_name,
            "last_four_digits": c.last_four_digits,
            "credit_limit": c.credit_limit,
            "effective_limit": effective_limit,
            "shared_limit_utilized": utilized,
            "shared_limit_id": c.shared_limit_id,
            "outstanding_amount": c.outstanding_amount,
            "available_limit": avail,
            "utilization_pct": util,
            "billing_cycle_day": c.billing_cycle_day,
            "statement_day": c.statement_day,
            "due_day": c.due_day,
            "reward_points": c.reward_points,
            "expiring_points": c.expiring_points,
            "reward_mode": c.reward_mode,
            "cashback_earned": c.cashback_earned,
        })
    return output


@router.post("/credit-cards", status_code=status.HTTP_201_CREATED)
async def create_credit_card(
    payload: CreditCardCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if payload.shared_limit_id is not None:
        pool_res = await db.execute(
            select(SharedCreditLimit).where(
                SharedCreditLimit.id == payload.shared_limit_id,
                SharedCreditLimit.user_id == current_user.id,
            )
        )
        if pool_res.scalar_one_or_none() is None:
            raise HTTPException(status_code=404, detail="Shared credit limit not found")
    card = CreditCard(
        user_id=current_user.id,
        bank_name=payload.bank_name,
        card_name=payload.card_name,
        last_four_digits=payload.last_four_digits,
        credit_limit=to_decimal(payload.credit_limit),
        shared_limit_id=payload.shared_limit_id,
        outstanding_amount=to_decimal(payload.outstanding_amount),
        billing_cycle_day=payload.billing_cycle_day,
        statement_day=payload.statement_day,
        due_day=payload.due_day,
        reward_points=payload.reward_points,
        reward_mode=payload.reward_mode,
    )
    db.add(card)
    await db.flush()
    return card


@router.put("/credit-cards/{card_id}")
async def update_credit_card(
    card_id: int,
    payload: CreditCardUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(CreditCard).where(
        CreditCard.id == card_id,
        CreditCard.user_id == current_user.id,
        CreditCard.is_archived.is_(False),
    ).with_for_update())
    card = result.scalar_one_or_none()
    if not card:
        raise HTTPException(status_code=404, detail="Credit card not found")
    if payload.shared_limit_id is not None:
        pool_result = await db.execute(select(SharedCreditLimit).where(
            SharedCreditLimit.id == payload.shared_limit_id,
            SharedCreditLimit.user_id == current_user.id,
        ))
        if pool_result.scalar_one_or_none() is None:
            raise HTTPException(status_code=404, detail="Shared credit limit not found")
    before = {"bank_name": card.bank_name, "card_name": card.card_name, "credit_limit": str(card.credit_limit)}
    card.bank_name = payload.bank_name
    card.card_name = payload.card_name
    card.last_four_digits = payload.last_four_digits
    card.credit_limit = to_decimal(payload.credit_limit)
    card.shared_limit_id = payload.shared_limit_id
    card.billing_cycle_day = payload.billing_cycle_day
    card.statement_day = payload.statement_day
    card.due_day = payload.due_day
    card.reward_mode = payload.reward_mode
    await record_audit(db, current_user.id, "credit_card", card.id, "edit", "Updated credit card details", before_state=before)
    return card


@router.delete("/credit-cards/{card_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_credit_card(
    card_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(CreditCard).where(
        CreditCard.id == card_id,
        CreditCard.user_id == current_user.id,
        CreditCard.is_archived.is_(False),
    ).with_for_update())
    card = result.scalar_one_or_none()
    if not card:
        raise HTTPException(status_code=404, detail="Credit card not found")
    if card.outstanding_amount > Decimal("0.00"):
        raise HTTPException(status_code=409, detail="Pay off the card balance before deleting this card")
    card.is_archived = True
    card.archived_at = datetime.now(timezone.utc)
    await record_audit(db, current_user.id, "credit_card", card.id, "delete", "Archived credit card; statements and history retained")


@router.post("/credit-cards/{card_id}/statements", status_code=status.HTTP_201_CREATED)
async def create_card_statement(
    card_id: int,
    payload: CreditCardStatementCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    card_res = await db.execute(
        select(CreditCard).where(
            CreditCard.id == card_id,
            CreditCard.user_id == current_user.id,
            CreditCard.is_archived.is_(False),
        )
    )
    if card_res.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="Credit card not found")
    if payload.payment_due_date < payload.statement_date:
        raise HTTPException(status_code=400, detail="Payment due date cannot precede the statement date")
    if payload.minimum_amount_due > payload.total_amount_due:
        raise HTTPException(status_code=400, detail="Minimum due cannot exceed total amount due")
    stmt = CreditCardStatement(
        user_id=current_user.id,
        credit_card_id=card_id,
        statement_date=payload.statement_date,
        payment_due_date=payload.payment_due_date,
        statement_amount=to_decimal(payload.statement_amount),
        minimum_amount_due=to_decimal(payload.minimum_amount_due),
        total_amount_due=to_decimal(payload.total_amount_due),
    )
    db.add(stmt)
    await db.flush()
    return stmt


@router.get("/credit-cards/{card_id}/statements")
async def list_card_statements(
    card_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(CreditCardStatement)
        .where(CreditCardStatement.credit_card_id == card_id, CreditCardStatement.user_id == current_user.id)
        .order_by(CreditCardStatement.statement_date.desc())
    )
    return res.scalars().all()


@router.post("/credit-cards/{card_id}/pay")
async def pay_credit_card_bill(
    card_id: int,
    payload: CreditCardPaymentCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Pays CC bill: reduces bank balance AND reduces card outstanding. Never creates a duplicate expense."""
    res = await db.execute(select(CreditCard).where(CreditCard.id == card_id, CreditCard.user_id == current_user.id).with_for_update())
    card = res.scalar_one_or_none()
    if not card:
        raise HTTPException(status_code=404, detail="Credit card not found")

    amt = to_decimal(payload.amount_paid)
    if amt > card.outstanding_amount:
        raise HTTPException(status_code=400, detail="Payment cannot exceed the card outstanding amount")
    payment = CreditCardPayment(
        user_id=current_user.id,
        credit_card_id=card.id,
        statement_id=payload.statement_id,
        bank_account_id=payload.bank_account_id,
        amount_paid=amt,
        payment_date=payload.payment_date,
        remarks=payload.remarks,
    )
    db.add(payment)
    await db.flush()

    card.outstanding_amount = to_decimal(max(Decimal("0.00"), card.outstanding_amount - amt))

    if payload.statement_id:
        st_res = await db.execute(
            select(CreditCardStatement).where(
                CreditCardStatement.id == payload.statement_id,
                CreditCardStatement.user_id == current_user.id,
            )
        )
        stmt = st_res.scalar_one_or_none()
        if not stmt or stmt.credit_card_id != card.id:
            raise HTTPException(status_code=404, detail="Credit card statement not found")
        if stmt.amount_paid + amt > stmt.total_amount_due:
            raise HTTPException(status_code=400, detail="Payment exceeds the statement balance")
        stmt.amount_paid = to_decimal(stmt.amount_paid + amt)
        if stmt.amount_paid >= stmt.total_amount_due:
            stmt.payment_status = "paid"
        elif stmt.amount_paid > Decimal("0.00"):
            stmt.payment_status = "partial"

    await post_bank_transaction(
        db=db,
        user_id=current_user.id,
        bank_account_id=payload.bank_account_id,
        tx_date=payload.payment_date,
        direction="debit",
        amount=amt,
        category_tag="cc_bill_payment",
        reference_type="credit_card_payment",
        reference_id=payment.id,
        description=f"Credit card bill payment: {card.bank_name} {card.card_name}",
    )
    await record_audit(db, current_user.id, "credit_card", card.id, "payment", f"Paid ₹{amt} towards {card.card_name}")
    return {"payment": payment, "new_outstanding": card.outstanding_amount}


@router.post("/credit-cards/{card_id}/rewards")
async def update_reward_points(
    card_id: int,
    payload: RewardPointUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(CreditCard).where(CreditCard.id == card_id, CreditCard.user_id == current_user.id, CreditCard.is_archived.is_(False)).with_for_update())
    card = res.scalar_one_or_none()
    if not card:
        raise HTTPException(status_code=404, detail="Credit card not found")

    description = (payload.description or "").strip()
    if card.reward_mode == "points":
        if payload.event_type not in ("earned", "redeemed", "expired") or payload.points <= 0:
            raise HTTPException(status_code=422, detail="Enter a positive number of points for this card")
        if payload.event_type == "earned":
            card.reward_points += payload.points
            description = description or "Reward points earned"
        else:
            if payload.points > card.reward_points:
                raise HTTPException(status_code=400, detail="Cannot redeem or expire more points than the current balance")
            card.reward_points -= payload.points
            if payload.event_type == "redeemed":
                if payload.redemption_kind is None:
                    raise HTTPException(status_code=422, detail="Choose whether the points were redeemed for a coupon, cashback, or another benefit")
                if not description:
                    raise HTTPException(status_code=422, detail="Enter the coupon, benefit, or cashback received for these points")
                if payload.redemption_kind == "cashback":
                    if not payload.cashback_amount or not payload.bank_account_id:
                        raise HTTPException(status_code=422, detail="Enter the cashback amount and bank account to credit")
            else:
                description = description or "Reward points expired"
    else:
        if payload.event_type != "cashback" or not payload.cashback_amount or not payload.bank_account_id:
            raise HTTPException(status_code=422, detail="Enter the cashback amount and bank account to credit")
        if not description:
            raise HTTPException(status_code=422, detail="Enter a description for the cashback")
        card.cashback_earned = to_decimal(card.cashback_earned + payload.cashback_amount)

    log = RewardPointLog(
        user_id=current_user.id,
        credit_card_id=card.id,
        event_date=payload.event_date,
        event_type=payload.event_type,
        points=payload.points,
        description=description[:200],
        redemption_kind=payload.redemption_kind,
        cashback_amount=payload.cashback_amount,
    )
    db.add(log)
    await db.flush()
    credit_cashback = payload.cashback_amount if (
        (card.reward_mode == "cashback" and payload.event_type == "cashback")
        or (card.reward_mode == "points" and payload.event_type == "redeemed" and payload.redemption_kind == "cashback")
    ) else None
    if credit_cashback is not None:
        await record_income_event(
            db=db, user_id=current_user.id, income_type="cashback", source=f"{card.bank_name} {card.card_name}",
            amount=credit_cashback, tds=Decimal("0.00"), income_date=payload.event_date, status_val="received",
            bank_account_id=payload.bank_account_id, remarks=description,
            reference_type="credit_card_reward", reference_id=log.id,
        )
    return {"reward_points": card.reward_points, "log": log}


@router.get("/liabilities")
async def list_liabilities(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(
        select(Liability).where(Liability.user_id == current_user.id, Liability.is_archived.is_(False))
        .order_by(Liability.status.asc(), Liability.end_date.asc())
    )
    return res.scalars().all()


@router.post("/liabilities", status_code=status.HTTP_201_CREATED)
async def create_liability(
    payload: LiabilityCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    liab = Liability(
        user_id=current_user.id,
        liability_name=payload.liability_name,
        liability_type=payload.liability_type,
        provider=payload.provider,
        original_purchase_amount=to_decimal(payload.original_purchase_amount),
        principal=to_decimal(payload.principal),
        interest_rate=to_decimal(payload.interest_rate, "0.0001"),
        gst_total=to_decimal(payload.gst_total),
        processing_fee=to_decimal(payload.processing_fee),
        total_payable=to_decimal(payload.total_payable),
        monthly_emi=to_decimal(payload.monthly_emi),
        total_tenure=payload.total_tenure,
        start_date=payload.start_date,
        end_date=payload.end_date,
        payment_due_day=payload.payment_due_day,
        outstanding_principal=to_decimal(payload.principal),
        remaining_payable=to_decimal(payload.total_payable),
    )
    db.add(liab)
    await db.flush()
    return liab


@router.get("/liabilities/{liability_id}/installments")
async def list_installments(
    liability_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(LoanInstallment)
        .where(LoanInstallment.liability_id == liability_id, LoanInstallment.user_id == current_user.id)
        .order_by(LoanInstallment.installment_number.asc())
    )
    return res.scalars().all()


@router.put("/liabilities/{liability_id}")
async def update_liability(
    liability_id: int,
    payload: LiabilityCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Liability).where(
        Liability.id == liability_id,
        Liability.user_id == current_user.id,
        Liability.is_archived.is_(False),
    ).with_for_update())
    liability = result.scalar_one_or_none()
    if not liability:
        raise HTTPException(status_code=404, detail="Liability not found")
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="End date cannot precede start date")
    paid = await db.execute(select(LoanInstallment).where(
        LoanInstallment.liability_id == liability.id,
        LoanInstallment.user_id == current_user.id,
    ))
    installments = paid.scalars().all()
    principal_paid = sum((item.principal_component for item in installments), Decimal("0.00"))
    total_paid = sum((item.total_paid for item in installments), Decimal("0.00"))
    new_principal = to_decimal(payload.principal)
    new_total_payable = to_decimal(payload.total_payable)
    if new_principal < principal_paid or new_total_payable < total_paid:
        raise HTTPException(status_code=409, detail="New loan totals cannot be lower than payments already recorded")
    if payload.total_tenure < len(installments):
        raise HTTPException(status_code=409, detail="Tenure cannot be shorter than installments already recorded")

    before = {"principal": str(liability.principal), "total_payable": str(liability.total_payable), "monthly_emi": str(liability.monthly_emi)}
    liability.liability_name = payload.liability_name
    liability.liability_type = payload.liability_type
    liability.provider = payload.provider
    liability.original_purchase_amount = to_decimal(payload.original_purchase_amount)
    liability.principal = new_principal
    liability.interest_rate = to_decimal(payload.interest_rate, "0.0001")
    liability.gst_total = to_decimal(payload.gst_total)
    liability.processing_fee = to_decimal(payload.processing_fee)
    liability.total_payable = new_total_payable
    liability.monthly_emi = to_decimal(payload.monthly_emi)
    liability.total_tenure = payload.total_tenure
    liability.start_date = payload.start_date
    liability.end_date = payload.end_date
    liability.payment_due_day = payload.payment_due_day
    liability.principal_paid = to_decimal(principal_paid)
    liability.outstanding_principal = to_decimal(new_principal - principal_paid)
    liability.remaining_payable = to_decimal(new_total_payable - total_paid)
    liability.completed_installments = len(installments)
    liability.interest_paid = to_decimal(sum((item.interest_component for item in installments), Decimal("0.00")))
    liability.gst_paid = to_decimal(sum((item.gst_component for item in installments), Decimal("0.00")))
    liability.other_charges_paid = to_decimal(sum((item.other_charges for item in installments), Decimal("0.00")))
    liability.status = "active" if liability.outstanding_principal > 0 else "closed"
    await record_audit(db, current_user.id, "liability", liability.id, "edit", "Updated liability terms", before_state=before)
    return liability


@router.delete("/liabilities/{liability_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_liability(
    liability_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Liability).where(
        Liability.id == liability_id,
        Liability.user_id == current_user.id,
        Liability.is_archived.is_(False),
    ).with_for_update())
    liability = result.scalar_one_or_none()
    if not liability:
        raise HTTPException(status_code=404, detail="Liability not found")
    liability.is_archived = True
    liability.archived_at = datetime.now(timezone.utc)
    await record_audit(db, current_user.id, "liability", liability.id, "delete", "Archived liability; EMI payment and bank history retained")


async def _recalculate_liability(db: AsyncSession, user_id: int, liability: Liability) -> None:
    result = await db.execute(select(LoanInstallment).where(
        LoanInstallment.liability_id == liability.id,
        LoanInstallment.user_id == user_id,
    ))
    installments = result.scalars().all()
    principal_paid = sum((item.principal_component for item in installments), Decimal("0.00"))
    total_paid = sum((item.total_paid for item in installments), Decimal("0.00"))
    liability.completed_installments = len(installments)
    liability.principal_paid = to_decimal(principal_paid)
    liability.interest_paid = to_decimal(sum((item.interest_component for item in installments), Decimal("0.00")))
    liability.gst_paid = to_decimal(sum((item.gst_component for item in installments), Decimal("0.00")))
    liability.other_charges_paid = to_decimal(sum((item.other_charges for item in installments), Decimal("0.00")))
    liability.outstanding_principal = to_decimal(max(Decimal("0.00"), liability.principal - principal_paid))
    liability.remaining_payable = to_decimal(max(Decimal("0.00"), liability.total_payable - total_paid))
    liability.status = "active" if liability.outstanding_principal > 0 else "closed"


@router.put("/liabilities/{liability_id}/installments/{installment_id}")
async def update_liability_installment(
    liability_id: int,
    installment_id: int,
    payload: InstallmentPayInput,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    liability_result = await db.execute(select(Liability).where(
        Liability.id == liability_id,
        Liability.user_id == current_user.id,
        Liability.is_archived.is_(False),
    ).with_for_update())
    liability = liability_result.scalar_one_or_none()
    installment_result = await db.execute(select(LoanInstallment).where(
        LoanInstallment.id == installment_id,
        LoanInstallment.liability_id == liability_id,
        LoanInstallment.user_id == current_user.id,
    ).with_for_update())
    installment = installment_result.scalar_one_or_none()
    if not liability or not installment:
        raise HTTPException(status_code=404, detail="Liability installment not found")

    new_total = to_decimal(payload.principal_component + payload.interest_component + payload.gst_component + payload.other_charges)
    result = await db.execute(select(LoanInstallment).where(
        LoanInstallment.liability_id == liability.id,
        LoanInstallment.user_id == current_user.id,
        LoanInstallment.id != installment.id,
    ))
    others = result.scalars().all()
    already_principal = sum((item.principal_component for item in others), Decimal("0.00"))
    already_total = sum((item.total_paid for item in others), Decimal("0.00"))
    if payload.principal_component > liability.principal - already_principal or new_total > liability.total_payable - already_total:
        raise HTTPException(status_code=409, detail="Corrected payment would exceed the liability totals")

    await reverse_linked_transactions(db, current_user.id, "loan_installment", installment.id, "loan_installment_correction", "Correction for edited EMI payment")
    installment.due_date = payload.paid_date
    installment.paid_date = payload.paid_date
    installment.principal_component = to_decimal(payload.principal_component)
    installment.interest_component = to_decimal(payload.interest_component)
    installment.gst_component = to_decimal(payload.gst_component)
    installment.other_charges = to_decimal(payload.other_charges)
    installment.total_paid = new_total
    installment.bank_account_id = payload.bank_account_id
    installment.is_prepayment = payload.is_prepayment
    installment.installment_number = len(others) + 1
    if payload.bank_account_id and new_total > 0:
        await post_bank_transaction(
            db, current_user.id, payload.bank_account_id, payload.paid_date, "debit", new_total,
            "loan_emi", "loan_installment", installment.id, f"EMI for {liability.liability_name}",
        )
    await _recalculate_liability(db, current_user.id, liability)
    await record_audit(db, current_user.id, "liability", liability.id, "edit_installment", "Updated EMI payment")
    return {"liability": liability, "installment": installment}


@router.delete("/liabilities/{liability_id}/installments/{installment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_liability_installment(
    liability_id: int,
    installment_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    liability_result = await db.execute(select(Liability).where(
        Liability.id == liability_id,
        Liability.user_id == current_user.id,
        Liability.is_archived.is_(False),
    ).with_for_update())
    liability = liability_result.scalar_one_or_none()
    installment_result = await db.execute(select(LoanInstallment).where(
        LoanInstallment.id == installment_id,
        LoanInstallment.liability_id == liability_id,
        LoanInstallment.user_id == current_user.id,
    ).with_for_update())
    installment = installment_result.scalar_one_or_none()
    if not liability or not installment:
        raise HTTPException(status_code=404, detail="Liability installment not found")
    await reverse_linked_transactions(db, current_user.id, "loan_installment", installment.id, "loan_installment_correction", "Correction for deleted EMI payment")
    await db.delete(installment)
    await _recalculate_liability(db, current_user.id, liability)
    await record_audit(db, current_user.id, "liability", liability.id, "delete_installment", "Deleted EMI payment and reversed bank entry")


@router.post("/liabilities/{liability_id}/pay")
async def pay_liability_installment(
    liability_id: int,
    payload: InstallmentPayInput,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(Liability).where(Liability.id == liability_id, Liability.user_id == current_user.id).with_for_update())
    liab = res.scalar_one_or_none()
    if not liab:
        raise HTTPException(status_code=404, detail="Liability not found")
    if liab.status != "active":
        raise HTTPException(status_code=409, detail="This liability is not active")

    p_comp = to_decimal(payload.principal_component)
    i_comp = to_decimal(payload.interest_component)
    g_comp = to_decimal(payload.gst_component)
    o_comp = to_decimal(payload.other_charges)
    total_paid = to_decimal(p_comp + i_comp + g_comp + o_comp)
    if p_comp > liab.outstanding_principal:
        raise HTTPException(status_code=400, detail="Principal payment exceeds outstanding principal")
    if total_paid > liab.remaining_payable:
        raise HTTPException(status_code=400, detail="Payment exceeds remaining payable")

    inst = LoanInstallment(
        user_id=current_user.id,
        liability_id=liab.id,
        installment_number=liab.completed_installments + 1,
        due_date=payload.paid_date,
        paid_date=payload.paid_date,
        principal_component=p_comp,
        interest_component=i_comp,
        gst_component=g_comp,
        other_charges=o_comp,
        total_paid=total_paid,
        bank_account_id=payload.bank_account_id,
        is_prepayment=payload.is_prepayment,
        status="paid",
    )
    db.add(inst)
    await db.flush()

    liab.completed_installments += 1
    liab.principal_paid = to_decimal(liab.principal_paid + p_comp)
    liab.interest_paid = to_decimal(liab.interest_paid + i_comp)
    liab.gst_paid = to_decimal(liab.gst_paid + g_comp)
    liab.other_charges_paid = to_decimal(liab.other_charges_paid + o_comp)
    liab.outstanding_principal = to_decimal(max(Decimal("0.00"), liab.outstanding_principal - p_comp))
    liab.remaining_payable = to_decimal(max(Decimal("0.00"), liab.remaining_payable - total_paid))
    if liab.outstanding_principal == Decimal("0.00"):
        liab.status = "prepaid" if payload.is_prepayment else "closed"

    if payload.bank_account_id:
        await post_bank_transaction(
            db=db,
            user_id=current_user.id,
            bank_account_id=payload.bank_account_id,
            tx_date=payload.paid_date,
            direction="debit",
            amount=total_paid,
            category_tag="loan_emi",
            reference_type="loan_installment",
            reference_id=inst.id,
            description=f"{'Prepayment' if payload.is_prepayment else 'EMI'} for {liab.liability_name}",
        )

    return {"liability": liab, "installment": inst}

