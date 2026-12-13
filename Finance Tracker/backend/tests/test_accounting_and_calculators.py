"""Comprehensive Backend Accounting, API, and Financial Calculation Tests."""
from datetime import date, datetime
from decimal import Decimal
from fastapi import HTTPException
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import Base
from app.core.config import IST
from app.core.security import hash_secret
from app.models.banking import BankAccount, Income
from app.models.credit_liabilities import CreditCard, Liability, SharedCreditLimit
from app.models.expenses import Expense, ExpenseSplit, Friend, RecurringTransaction
from app.models.investments import Bond, StockHolding, StockPurchaseLot
from app.models.user import User
from app.routers.credit_liabilities import create_card_statement, pay_credit_card_bill, pay_liability_installment
from app.routers.expenses import create_expense, recover_friend_expense
from app.routers.planning import confirm_recurring_payment
from app.routers.investments import buy_stock, record_bond_interest, repay_bond_principal, sell_stock_fifo
from app.schemas.finance import CreditCardPaymentCreate, CreditCardStatementCreate, ExpenseCreate, ExpenseRecoverInput, InstallmentPayInput
from app.schemas.investments import BondInterestInput, BondPrincipalRepayInput, StockBuyInput, StockSellInput
from app.services.accounting import get_card_available_limit
from app.services.calculators import calculate_cagr, calculate_emi, calculate_fd, calculate_indian_income_tax, calculate_sip


@pytest_asyncio.fixture
async def db():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session
    await engine.dispose()


@pytest_asyncio.fixture
async def user_and_bank(db: AsyncSession):
    user = User(email="test@wealthpulse.in", full_name="Test User", hashed_password=hash_secret("StrongPass123"))
    db.add(user)
    await db.flush()
    bank = BankAccount(
        user_id=user.id,
        bank_name="HDFC Bank",
        account_nickname="Salary",
        account_type="salary",
        opening_balance=Decimal("500000.00"),
        current_balance=Decimal("500000.00"),
    )
    db.add(bank)
    await db.flush()
    return user, bank


@pytest.mark.asyncio
async def test_stock_fifo_multiple_lots_and_partial_sale(db: AsyncSession, user_and_bank):
    user, bank = user_and_bank
    await buy_stock(
        StockBuyInput(
            company_name="TCS", symbol="TCS", exchange="NSE", sector="IT",
            purchase_date=date(2024, 1, 10), quantity=Decimal("10"), purchase_price=Decimal("3000"),
            brokerage_and_charges=Decimal("50"), bank_account_id=bank.id,
        ),
        current_user=user, db=db,
    )
    res2 = await buy_stock(
        StockBuyInput(
            company_name="TCS", symbol="TCS", exchange="NSE", sector="IT",
            purchase_date=date(2024, 6, 15), quantity=Decimal("10"), purchase_price=Decimal("4000"),
            brokerage_and_charges=Decimal("50"), bank_account_id=bank.id,
        ),
        current_user=user, db=db,
    )
    holding = res2["holding"]
    # Bank balance reduced by 30050 + 40050 = 70100 -> 429900
    assert bank.current_balance == Decimal("429900.00")

    # Sell 15 shares @ 4500 (10 from Lot 1 @ 3005/sh + 5 from Lot 2 @ 4005/sh)
    sale = await sell_stock_fifo(
        holding.id,
        StockSellInput(
            selling_date=date(2025, 2, 1), quantity_sold=Decimal("15"),
            selling_price=Decimal("4500"), transaction_charges=Decimal("100"),
            bank_account_id=bank.id,
        ),
        current_user=user, db=db,
    )
    # Cost basis = 30050 + (40050 / 2) = 50075.00; Net proceeds = 67500 - 100 = 67400; Realised PnL = 17325.00
    assert sale.cost_basis == Decimal("50075.00")
    assert sale.realised_pnl == Decimal("17325.00")


@pytest.mark.asyncio
async def test_credit_card_shared_limit_and_bill_payment(db: AsyncSession, user_and_bank):
    user, bank = user_and_bank
    pool = SharedCreditLimit(user_id=user.id, group_name="HDFC Shared", total_limit=Decimal("150000.00"))
    db.add(pool)
    await db.flush()

    c1 = CreditCard(user_id=user.id, bank_name="HDFC", card_name="Regalia", last_four_digits="1111", credit_limit=Decimal("150000.00"), shared_limit_id=pool.id)
    c2 = CreditCard(user_id=user.id, bank_name="HDFC", card_name="Tata Neu", last_four_digits="2222", credit_limit=Decimal("150000.00"), shared_limit_id=pool.id)
    db.add_all([c1, c2])
    await db.flush()

    await create_expense(
        ExpenseCreate(
            transaction_date=date(2026, 12, 1), total_amount_paid=Decimal("12000.00"),
            description="Flight tickets", expense_type="Travel", category="Travel",
            payment_method="credit_card", credit_card_id=c1.id,
        ),
        current_user=user, db=db,
    )
    # Bank balance must NOT decrease on CC expense
    assert bank.current_balance == Decimal("500000.00")
    assert c1.outstanding_amount == Decimal("12000.00")
    # Shared available limit on c2 must reflect c1's spend
    assert await get_card_available_limit(db, user.id, c2) == Decimal("138000.00")

    # Pay CC bill from bank
    await pay_credit_card_bill(
        c1.id,
        CreditCardPaymentCreate(bank_account_id=bank.id, amount_paid=Decimal("12000.00"), payment_date=date(2026, 12, 5)),
        current_user=user, db=db,
    )
    assert bank.current_balance == Decimal("488000.00")
    assert c1.outstanding_amount == Decimal("0.00")


@pytest.mark.asyncio
async def test_bond_interest_vs_principal_repayment(db: AsyncSession, user_and_bank):
    user, bank = user_and_bank
    bond = Bond(
        user_id=user.id, bond_name="REC 54EC", issuer="REC",
        principal=Decimal("100000.00"), outstanding_principal=Decimal("100000.00"),
        interest_rate=Decimal("5.25"), purchase_date=date(2025, 1, 1), maturity_date=date(2030, 1, 1),
        interest_frequency="annual",
    )
    db.add(bond)
    await db.flush()

    # Interest increases bank & creates Income
    await record_bond_interest(
        bond.id, BondInterestInput(payment_date=date(2026, 1, 1), amount=Decimal("5250.00"), bank_account_id=bank.id),
        current_user=user, db=db,
    )
    assert bank.current_balance == Decimal("505250.00")
    assert bond.outstanding_principal == Decimal("100000.00")

    # Principal repayment credits bank, reduces bond principal, does NOT create Income
    await repay_bond_principal(
        bond.id, BondPrincipalRepayInput(repayment_date=date(2026, 6, 1), amount=Decimal("40000.00"), bank_account_id=bank.id),
        current_user=user, db=db,
    )
    assert bank.current_balance == Decimal("545250.00")
    assert bond.outstanding_principal == Decimal("60000.00")
    assert bond.principal_returned == Decimal("40000.00")


@pytest.mark.asyncio
async def test_loan_emi_split_and_offline_idempotency(db: AsyncSession, user_and_bank):
    user, bank = user_and_bank
    liab = Liability(
        user_id=user.id, liability_name="Car Loan", liability_type="vehicle_loan", provider="SBI",
        original_purchase_amount=Decimal("600000.00"), principal=Decimal("500000.00"),
        interest_rate=Decimal("9.00"), total_payable=Decimal("600000.00"),
        monthly_emi=Decimal("12000.00"), total_tenure=60,
        start_date=date(2026, 1, 1), end_date=date(2031, 1, 1),
        outstanding_principal=Decimal("500000.00"), remaining_payable=Decimal("600000.00"),
    )
    db.add(liab)
    await db.flush()

    await pay_liability_installment(
        liab.id,
        InstallmentPayInput(
            paid_date=date(2026, 2, 5), principal_component=Decimal("8250.00"),
            interest_component=Decimal("3750.00"), gst_component=Decimal("0.00"),
            bank_account_id=bank.id,
        ),
        current_user=user, db=db,
    )
    assert liab.outstanding_principal == Decimal("491750.00")
    assert liab.interest_paid == Decimal("3750.00")
    assert bank.current_balance == Decimal("488000.00")

    # Offline idempotency
    e1 = await create_expense(
        ExpenseCreate(
            transaction_date=date(2026, 12, 10), total_amount_paid=Decimal("500.00"),
            description="Coffee", expense_type="Food", category="Cafes",
            payment_method="upi", bank_account_id=bank.id, client_tx_id="offline-uuid-123",
        ),
        current_user=user, db=db,
    )
    e2 = await create_expense(
        ExpenseCreate(
            transaction_date=date(2026, 12, 10), total_amount_paid=Decimal("500.00"),
            description="Coffee", expense_type="Food", category="Cafes",
            payment_method="upi", bank_account_id=bank.id, client_tx_id="offline-uuid-123",
        ),
        current_user=user, db=db,
    )
    assert e1.id == e2.id
    assert bank.current_balance == Decimal("487500.00")


@pytest.mark.asyncio
async def test_friend_recovery_cannot_exceed_remaining_share(db: AsyncSession, user_and_bank):
    user, _ = user_and_bank
    friend = Friend(user_id=user.id, name="Friend")
    db.add(friend)
    await db.flush()
    expense = Expense(
        user_id=user.id, transaction_date=date(2026, 12, 1), financial_year="2026-27",
        total_amount_paid=Decimal("1000.00"), description="Dinner", expense_type="Food",
        category="Restaurants", payment_method="cash", amount_spent_for_friends=Decimal("600.00"),
        personal_expense=Decimal("400.00"), amount_recoverable=Decimal("600.00"), amount_recovered=Decimal("0.00"),
    )
    db.add(expense)
    await db.flush()
    db.add(ExpenseSplit(user_id=user.id, expense_id=expense.id, friend_id=friend.id, share_amount=Decimal("600.00")))
    await db.flush()

    with pytest.raises(HTTPException) as err:
        await recover_friend_expense(
            expense.id,
            ExpenseRecoverInput(amount_recovered=Decimal("700.00"), friend_id=friend.id, recovery_date=date(2026, 12, 2)),
            current_user=user, db=db,
        )
    assert err.value.status_code == 400
    assert expense.amount_recovered == Decimal("0.00")


@pytest.mark.asyncio
async def test_statement_cannot_be_attached_to_another_users_card(db: AsyncSession, user_and_bank):
    user, _ = user_and_bank
    other = User(email="other@example.com", full_name="Other", hashed_password=hash_secret("StrongPass123"))
    db.add(other)
    await db.flush()
    card = CreditCard(user_id=other.id, bank_name="Bank", card_name="Card", last_four_digits="1234", credit_limit=Decimal("50000.00"))
    db.add(card)
    await db.flush()

    with pytest.raises(HTTPException) as err:
        await create_card_statement(
            card.id,
            CreditCardStatementCreate(
                statement_date=date(2026, 12, 1), payment_due_date=date(2026, 12, 20),
                statement_amount=Decimal("100.00"), minimum_amount_due=Decimal("10.00"), total_amount_due=Decimal("100.00"),
            ),
            current_user=user, db=db,
        )
    assert err.value.status_code == 404


@pytest.mark.asyncio
async def test_recurring_payment_confirmation_is_not_repeatable(db: AsyncSession, user_and_bank):
    user, bank = user_and_bank
    due_date = datetime.now(IST).date()
    recurring = RecurringTransaction(
        user_id=user.id, title="Rent", tx_kind="rent", amount=Decimal("10000.00"), frequency="monthly",
        start_date=due_date, next_due_date=due_date, bank_account_id=bank.id,
    )
    db.add(recurring)
    await db.flush()

    await confirm_recurring_payment(recurring.id, due_date, current_user=user, db=db)
    assert bank.current_balance == Decimal("490000.00")
    with pytest.raises(HTTPException) as err:
        await confirm_recurring_payment(recurring.id, due_date, current_user=user, db=db)
    assert err.value.status_code == 409
    assert bank.current_balance == Decimal("490000.00")


def test_financial_calculators():
    emi = calculate_emi(Decimal("500000"), Decimal("10"), 60)
    assert emi["monthly_emi"] == Decimal("10623.52")
    sip = calculate_sip(Decimal("10000"), Decimal("12"), 10, Decimal("10"))
    assert sip["total_invested"] > Decimal("1200000.00")
    assert sip["final_corpus"] > sip["total_invested"]
    fd = calculate_fd(Decimal("100000"), Decimal("7"), Decimal("1"))
    assert fd["maturity_amount"] == Decimal("107185.90")
    cagr = calculate_cagr(Decimal("100000"), Decimal("200000"), Decimal("5"))
    assert cagr["cagr_percent"] == Decimal("14.87")
    tax = calculate_indian_income_tax(Decimal("1000000"), Decimal("0"), Decimal("0"), Decimal("0"), Decimal("0"), Decimal("0"), Decimal("0"), "new")
    assert tax["estimated_total_tax"] == Decimal("0.00")
