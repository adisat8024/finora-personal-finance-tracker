from datetime import datetime, timezone
from decimal import Decimal
from dateutil.relativedelta import relativedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import IST, to_decimal
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.investments import (
    Bond,
    BondInterestPayment,
    BondPrincipalRepayment,
    CorporateAction,
    FixedDeposit,
    Investment,
    MutualFund,
    MutualFundTransaction,
    NPSAccount,
    NPSContribution,
    RecurringDeposit,
    StockHolding,
    StockPurchaseLot,
    StockSale,
    StockWatchlist,
)
from app.models.user import User
from app.schemas.investments import (
    BondCreate,
    BondInterestInput,
    BondPrincipalRepayInput,
    CorporateActionInput,
    FDCreate,
    GenericInvestmentCreate,
    MutualFundCreate,
    MutualFundUpdate,
    MutualFundTxCreate,
    NPSAccountCreate,
    NPSAccountUpdate,
    NPSContributionCreate,
    RDCreate,
    StockBuyInput,
    StockPriceManualUpdate,
    StockHoldingUpdate,
    StockSellInput,
    BondUpdate,
)
from app.services.accounting import post_bank_transaction, record_audit, record_income_event, reverse_linked_transactions
from app.services.market_data import fetch_amfi_nav_by_code, fetch_public_nps_nav_snapshot, fetch_public_nps_schemes, fetch_public_nse_bhavcopy, refresh_user_daily_prices, search_public_amfi_schemes, set_manual_market_price

router = APIRouter(prefix="/investments", tags=["Investments"])


async def mutual_fund_position(db: AsyncSession, fund_id: int) -> tuple[Decimal, Decimal, Decimal]:
    """Replay fund transactions at average cost and return units, remaining basis, realised P&L."""
    result = await db.execute(select(MutualFundTransaction).where(
        MutualFundTransaction.fund_id == fund_id,
    ).order_by(MutualFundTransaction.transaction_date, MutualFundTransaction.id))
    units = Decimal("0.0000")
    basis = Decimal("0.00")
    realised = Decimal("0.00")
    for tx in result.scalars().all():
        if tx.tx_type in ("sip", "lumpsum", "additional"):
            units += tx.units
            basis += tx.amount
        elif tx.tx_type in ("redemption", "swp") and units > 0:
            sold = min(tx.units, units)
            cost_sold = to_decimal(basis * sold / units)
            realised += tx.amount - cost_sold
            units -= sold
            basis -= cost_sold
    return to_decimal(units, "0.0001"), to_decimal(basis), to_decimal(realised)


@router.post("/market-data/refresh")
async def refresh_daily_market_data(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Refresh daily NSE close, AMFI NAV and linked NPS NAV values from public feeds."""
    return await refresh_user_daily_prices(db, current_user.id)


@router.get("/etfs/symbols")
async def search_etf_symbols(q: str = "", current_user: User = Depends(get_current_user)):
    """Search the cached full NSE daily list locally for listed ETF instruments."""
    _, _, instruments = await fetch_public_nse_bhavcopy()
    needle = q.strip().casefold()
    etfs = [item for item in instruments if (
        " ETF" in f" {item['company_name'].upper()} "
        or "BEES" in item["symbol"]
        or item["symbol"].endswith("ETF")
        or "LIQUIDCASE" in item["symbol"]
    )]
    if needle:
        etfs = [item for item in etfs if needle in item["symbol"].casefold() or needle in item["company_name"].casefold()]
    return sorted(etfs, key=lambda item: (not item["symbol"].casefold().startswith(needle), item["company_name"].casefold()))[:30]


@router.get("/stocks")
async def list_stocks(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(
        select(StockHolding).where(StockHolding.user_id == current_user.id, StockHolding.is_archived.is_(False))
    )
    holdings = res.scalars().all()
    result = []
    for h in holdings:
        lots_res = await db.execute(
            select(StockPurchaseLot)
            .where(StockPurchaseLot.holding_id == h.id, StockPurchaseLot.remaining_quantity > 0)
            .order_by(StockPurchaseLot.purchase_date.asc(), StockPurchaseLot.id.asc())
        )
        lots = lots_res.scalars().all()
        rem_qty = sum((l.remaining_quantity for l in lots), Decimal("0.0000"))
        rem_cost = Decimal("0.00")
        for l in lots:
            unit_cost = l.total_purchase_cost / l.quantity
            rem_cost += unit_cost * l.remaining_quantity
        rem_cost = to_decimal(rem_cost)
        cur_val = to_decimal(rem_qty * h.current_price) if h.current_price is not None else rem_cost
        unrealised = to_decimal(cur_val - rem_cost) if h.current_price is not None else Decimal("0.00")
        result.append({
            "id": h.id,
            "company_name": h.company_name,
            "symbol": h.symbol,
            "exchange": h.exchange,
            "sector": h.sector,
            "remaining_quantity": rem_qty,
            "invested_value": rem_cost,
            "current_price": h.current_price,
            "previous_close": h.previous_close,
            "market_price_date": h.market_price_date,
            "current_value": cur_val,
            "unrealised_pnl": unrealised,
            "last_price_updated_at": h.last_price_updated_at,
            "lots": lots,
        })
    return result


@router.get("/stocks/symbols")
async def search_stock_symbols(q: str = "", current_user: User = Depends(get_current_user)):
    """Search the cached market-wide NSE symbol list; the search term is never sent upstream."""
    try:
        _, _, instruments = await fetch_public_nse_bhavcopy()
    except Exception as exc:
        raise HTTPException(status_code=503, detail="NSE symbol list is temporarily unavailable") from exc
    query = q.strip().casefold()
    matches = [item for item in instruments if not query or query in item["symbol"].casefold() or query in item["company_name"].casefold()]
    matches.sort(key=lambda item: (not item["symbol"].casefold().startswith(query), item["symbol"]))
    return matches[:30]


@router.post("/stocks/buy", status_code=status.HTTP_201_CREATED)
async def buy_stock(
    payload: StockBuyInput,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    sym = payload.symbol.upper().strip()
    try:
        _, _, listed_symbols = await fetch_public_nse_bhavcopy()
    except Exception as exc:
        raise HTTPException(status_code=503, detail="NSE symbol options are temporarily unavailable") from exc
    if sym not in {item["symbol"] for item in listed_symbols}:
        raise HTTPException(status_code=422, detail="Select a listed NSE equity symbol from the suggestions")
    res = await db.execute(
        select(StockHolding).where(
            StockHolding.user_id == current_user.id,
            StockHolding.symbol == sym,
            StockHolding.exchange == payload.exchange.upper(),
        )
    )
    holding = res.scalar_one_or_none()
    if not holding:
        holding = StockHolding(
            user_id=current_user.id,
            company_name=payload.company_name,
            symbol=sym,
            exchange=payload.exchange.upper(),
            sector=payload.sector,
        )
        db.add(holding)
        await db.flush()

    qty = to_decimal(payload.quantity, "0.0001")
    price = to_decimal(payload.purchase_price, "0.0001")
    charges = to_decimal(payload.brokerage_and_charges)
    total_cost = to_decimal(qty * price + charges)

    lot = StockPurchaseLot(
        user_id=current_user.id,
        holding_id=holding.id,
        purchase_date=payload.purchase_date,
        quantity=qty,
        remaining_quantity=qty,
        purchase_price=price,
        brokerage_and_charges=charges,
        total_purchase_cost=total_cost,
        bank_account_id=payload.bank_account_id,
    )
    db.add(lot)
    await db.flush()

    if payload.bank_account_id:
        await post_bank_transaction(
            db=db,
            user_id=current_user.id,
            bank_account_id=payload.bank_account_id,
            tx_date=payload.purchase_date,
            direction="debit",
            amount=total_cost,
            category_tag="stock_purchase",
            reference_type="stock_lot",
            reference_id=lot.id,
            description=f"Buy {qty} {sym} @ ₹{price}",
        )

    await record_audit(db, current_user.id, "stock_lot", lot.id, "buy", f"Bought {qty} {sym} for ₹{total_cost}")
    return {"holding": holding, "lot": lot}


@router.post("/stocks/{holding_id}/sell")
async def sell_stock_fifo(
    holding_id: int,
    payload: StockSellInput,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """FIFO stock sale matching oldest purchase lots first."""
    h_res = await db.execute(select(StockHolding).where(StockHolding.id == holding_id, StockHolding.user_id == current_user.id).with_for_update())
    holding = h_res.scalar_one_or_none()
    if not holding:
        raise HTTPException(status_code=404, detail="Stock holding not found")

    lots_res = await db.execute(
        select(StockPurchaseLot)
        .where(StockPurchaseLot.holding_id == holding.id, StockPurchaseLot.remaining_quantity > 0)
        .order_by(StockPurchaseLot.purchase_date.asc(), StockPurchaseLot.id.asc())
    )
    lots = lots_res.scalars().all()
    total_avail = sum((l.remaining_quantity for l in lots), Decimal("0.0000"))
    qty_to_sell = to_decimal(payload.quantity_sold, "0.0001")
    if qty_to_sell > total_avail:
        raise HTTPException(status_code=400, detail=f"Insufficient shares: available {total_avail}, requested {qty_to_sell}")

    remaining_to_match = qty_to_sell
    cost_basis = Decimal("0.00")
    weighted_days = Decimal("0")
    short_term_cost = Decimal("0.00")
    long_term_cost = Decimal("0.00")
    short_term_quantity = Decimal("0.0000")
    long_term_quantity = Decimal("0.0000")

    for lot in lots:
        if remaining_to_match <= Decimal("0"):
            break
        take = min(lot.remaining_quantity, remaining_to_match)
        unit_cost = lot.total_purchase_cost / lot.quantity
        cost_basis += unit_cost * take
        days_held = max(0, (payload.selling_date - lot.purchase_date).days)
        weighted_days += Decimal(days_held) * take
        if payload.selling_date > lot.purchase_date + relativedelta(months=12):
            long_term_cost += unit_cost * take
            long_term_quantity += take
        else:
            short_term_cost += unit_cost * take
            short_term_quantity += take
        lot.remaining_quantity = to_decimal(lot.remaining_quantity - take, "0.0001")
        remaining_to_match = to_decimal(remaining_to_match - take, "0.0001")

    cost_basis = to_decimal(cost_basis)
    sell_price = to_decimal(payload.selling_price, "0.0001")
    charges = to_decimal(payload.transaction_charges)
    net_proceeds = to_decimal(qty_to_sell * sell_price - charges)
    realised_pnl = to_decimal(net_proceeds - cost_basis)
    short_term_proceeds = to_decimal(short_term_quantity * sell_price - charges * short_term_quantity / qty_to_sell) if short_term_quantity else Decimal("0.00")
    long_term_proceeds = to_decimal(long_term_quantity * sell_price - charges * long_term_quantity / qty_to_sell) if long_term_quantity else Decimal("0.00")
    short_term_realised = to_decimal(short_term_proceeds - short_term_cost)
    long_term_realised = to_decimal(long_term_proceeds - long_term_cost)
    avg_days = int(weighted_days / qty_to_sell)

    sale = StockSale(
        user_id=current_user.id,
        holding_id=holding.id,
        selling_date=payload.selling_date,
        quantity_sold=qty_to_sell,
        selling_price=sell_price,
        transaction_charges=charges,
        cost_basis=cost_basis,
        realised_pnl=realised_pnl,
        short_term_realised_pnl=short_term_realised,
        long_term_realised_pnl=long_term_realised,
        holding_days_avg=avg_days,
        is_ltcg=short_term_quantity == 0,
        bank_account_id=payload.bank_account_id,
        remarks=payload.remarks,
    )
    db.add(sale)
    await db.flush()

    if payload.bank_account_id and net_proceeds > Decimal("0.00"):
        await post_bank_transaction(
            db=db,
            user_id=current_user.id,
            bank_account_id=payload.bank_account_id,
            tx_date=payload.selling_date,
            direction="credit",
            amount=net_proceeds,
            category_tag="stock_sale",
            reference_type="stock_sale",
            reference_id=sale.id,
            description=f"Sell {qty_to_sell} {holding.symbol} @ ₹{sell_price}",
        )

    return sale


@router.patch("/stocks/{holding_id}/price")
async def update_stock_price_manual(
    holding_id: int,
    payload: StockPriceManualUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    h_res = await db.execute(select(StockHolding).where(StockHolding.id == holding_id, StockHolding.user_id == current_user.id))
    holding = h_res.scalar_one_or_none()
    if not holding:
        raise HTTPException(status_code=404, detail="Stock holding not found")

    holding.current_price = to_decimal(payload.current_price, "0.0001")
    if payload.previous_close is not None:
        holding.previous_close = to_decimal(payload.previous_close, "0.0001")
    holding.last_price_updated_at = datetime.now(timezone.utc)
    holding.market_price_date = datetime.now(IST).date()
    await set_manual_market_price(db, "stock", holding.symbol, holding.company_name, holding.current_price, holding.previous_close)
    return holding


@router.put("/stocks/{holding_id}")
async def update_stock_holding(holding_id: int, payload: StockHoldingUpdate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(StockHolding).where(StockHolding.id == holding_id, StockHolding.user_id == current_user.id, StockHolding.is_archived.is_(False)))
    holding = res.scalar_one_or_none()
    if not holding:
        raise HTTPException(status_code=404, detail="Stock holding not found")
    holding.company_name = payload.company_name
    holding.sector = payload.sector
    return holding


@router.delete("/stocks/{holding_id}")
async def archive_stock_holding(holding_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(StockHolding).where(StockHolding.id == holding_id, StockHolding.user_id == current_user.id, StockHolding.is_archived.is_(False)))
    holding = res.scalar_one_or_none()
    if not holding:
        raise HTTPException(status_code=404, detail="Stock holding not found")
    lots = (await db.execute(select(StockPurchaseLot).where(StockPurchaseLot.holding_id == holding.id))).scalars().all()
    sales = (await db.execute(select(StockSale).where(StockSale.holding_id == holding.id))).scalars().all()
    for lot in lots:
        await reverse_linked_transactions(db, current_user.id, "stock_lot", lot.id, "stock_lot_correction", f"Correction for archived stock lot {holding.symbol}")
    for sale in sales:
        await reverse_linked_transactions(db, current_user.id, "stock_sale", sale.id, "stock_sale_correction", f"Correction for archived stock sale {holding.symbol}")
    holding.is_archived = True
    holding.archived_at = datetime.now(timezone.utc)
    return {"message": "Stock holding archived"}


@router.post("/stocks/{holding_id}/corporate-actions", status_code=status.HTTP_201_CREATED)
async def add_corporate_action(
    holding_id: int,
    payload: CorporateActionInput,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    h_res = await db.execute(select(StockHolding).where(StockHolding.id == holding_id, StockHolding.user_id == current_user.id))
    holding = h_res.scalar_one_or_none()
    if not holding:
        raise HTTPException(status_code=404, detail="Stock holding not found")

    ca = CorporateAction(
        user_id=current_user.id,
        holding_id=holding.id,
        action_type=payload.action_type,
        action_date=payload.action_date,
        ratio_or_amount=to_decimal(payload.ratio_or_amount, "0.0001"),
        notes=payload.notes,
    )
    db.add(ca)
    await db.flush()

    if payload.action_type == "dividend":
        await record_income_event(
            db=db,
            user_id=current_user.id,
            income_type="stock_dividend",
            source=holding.company_name,
            amount=to_decimal(payload.ratio_or_amount),
            tds=Decimal("0.00"),
            income_date=payload.action_date,
            status_val="received",
            bank_account_id=payload.bank_account_id,
            reference_type="corporate_action",
            reference_id=ca.id,
        )
    elif payload.action_type == "split":
        lots_res = await db.execute(select(StockPurchaseLot).where(StockPurchaseLot.holding_id == holding.id, StockPurchaseLot.remaining_quantity > 0))
        factor = Decimal(str(payload.ratio_or_amount))
        for lot in lots_res.scalars().all():
            lot.quantity = to_decimal(lot.quantity * factor, "0.0001")
            lot.remaining_quantity = to_decimal(lot.remaining_quantity * factor, "0.0001")
            lot.purchase_price = to_decimal(lot.purchase_price / factor, "0.0001")

    return ca


@router.get("/stocks/watchlist")
async def list_watchlist(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(StockWatchlist).where(StockWatchlist.user_id == current_user.id))
    return res.scalars().all()


@router.post("/stocks/watchlist", status_code=status.HTTP_201_CREATED)
async def add_watchlist(
    symbol: str,
    company_name: str,
    target_alert_price: Decimal | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    w = StockWatchlist(
        user_id=current_user.id,
        symbol=symbol.upper(),
        company_name=company_name,
        target_alert_price=to_decimal(target_alert_price, "0.0001") if target_alert_price else None,
    )
    db.add(w)
    await db.flush()
    return w


@router.get("/mutual-funds")
async def list_mutual_funds(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(MutualFund).where(MutualFund.user_id == current_user.id, MutualFund.is_archived.is_(False)))
    funds = res.scalars().all()
    out = []
    for f in funds:
        units, invested, realised = await mutual_fund_position(db, f.id)
        cur_val = to_decimal(units * f.current_nav) if f.current_nav is not None else to_decimal(invested)
        out.append({
            "id": f.id,
            "fund_name": f.fund_name,
            "amfi_scheme_code": f.amfi_scheme_code,
            "amc": f.amc,
            "scheme_category": f.scheme_category,
            "plan_type": f.plan_type,
            "option_type": f.option_type,
            "is_elss": f.is_elss,
            "sip_paused": f.sip_paused,
            "total_units": to_decimal(units, "0.0001"),
            "invested_amount": to_decimal(invested),
            "current_nav": f.current_nav,
            "current_value": cur_val,
            "unrealised_pnl": to_decimal(cur_val - invested),
            "realised_pnl": to_decimal(realised),
            "last_nav_updated_at": f.last_nav_updated_at,
            "nav_date": f.nav_date,
        })
    return out


@router.post("/mutual-funds", status_code=status.HTTP_201_CREATED)
async def create_mutual_fund(
    payload: MutualFundCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    mf = MutualFund(
        user_id=current_user.id,
        fund_name=payload.fund_name,
        amfi_scheme_code=payload.amfi_scheme_code,
        amc=payload.amc,
        scheme_category=payload.scheme_category,
        plan_type=payload.plan_type,
        option_type=payload.option_type,
        is_elss=payload.is_elss,
        expense_ratio=payload.expense_ratio,
        exit_load_info=payload.exit_load_info,
        lock_in_days=payload.lock_in_days,
        current_nav=to_decimal(payload.current_nav, "0.0001") if payload.current_nav else None,
        last_nav_updated_at=datetime.now(timezone.utc) if payload.current_nav else None,
        nav_date=payload.nav_date,
    )
    db.add(mf)
    await db.flush()
    return mf


@router.get("/mutual-funds/schemes")
async def search_mutual_fund_schemes(q: str = "", current_user: User = Depends(get_current_user)):
    """Search the full public AMFI NAVAll list locally; no search term is sent upstream."""
    try:
        return await search_public_amfi_schemes(q)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="AMFI scheme list is temporarily unavailable") from exc


@router.put("/mutual-funds/{fund_id}")
async def update_mutual_fund(fund_id: int, payload: MutualFundUpdate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(MutualFund).where(MutualFund.id == fund_id, MutualFund.user_id == current_user.id, MutualFund.is_archived.is_(False)))
    fund = res.scalar_one_or_none()
    if not fund:
        raise HTTPException(status_code=404, detail="Mutual fund not found")
    fund.fund_name, fund.amc, fund.scheme_category = payload.fund_name, payload.amc, payload.scheme_category
    return fund


@router.delete("/mutual-funds/{fund_id}")
async def archive_mutual_fund(fund_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(MutualFund).where(MutualFund.id == fund_id, MutualFund.user_id == current_user.id, MutualFund.is_archived.is_(False)))
    fund = res.scalar_one_or_none()
    if not fund:
        raise HTTPException(status_code=404, detail="Mutual fund not found")
    transactions = (await db.execute(select(MutualFundTransaction).where(
        MutualFundTransaction.fund_id == fund.id,
        MutualFundTransaction.user_id == current_user.id,
    ))).scalars().all()
    for transaction in transactions:
        await reverse_linked_transactions(db, current_user.id, "mf_tx", transaction.id, "mf_tx_correction", f"Correction for archived mutual fund transaction {fund.fund_name}")
    fund.is_archived = True
    fund.archived_at = datetime.now(timezone.utc)
    return {"message": "Mutual fund archived"}


@router.post("/mutual-funds/{fund_id}/refresh-nav")
async def refresh_mf_nav(
    fund_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(MutualFund).where(MutualFund.id == fund_id, MutualFund.user_id == current_user.id))
    mf = res.scalar_one_or_none()
    if not mf or not mf.amfi_scheme_code:
        raise HTTPException(status_code=400, detail="AMFI scheme code not configured for this fund")
    data = await fetch_amfi_nav_by_code(db, mf.amfi_scheme_code)
    if not data:
        raise HTTPException(status_code=503, detail="AMFI NAV unavailable; please update NAV manually")
    mf.current_nav = data["price"]
    mf.last_nav_updated_at = data["last_updated"]
    if data.get("nav_date") is not None:
        mf.nav_date = data["nav_date"]
    return mf


@router.post("/mutual-funds/{fund_id}/transactions", status_code=status.HTTP_201_CREATED)
async def add_mf_transaction(
    fund_id: int,
    payload: MutualFundTxCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(MutualFund).where(MutualFund.id == fund_id, MutualFund.user_id == current_user.id))
    mf = res.scalar_one_or_none()
    if not mf:
        raise HTTPException(status_code=404, detail="Mutual fund not found")

    nav = to_decimal(payload.nav, "0.0001")
    amt = to_decimal(payload.amount)
    units = to_decimal(payload.units, "0.0001") if payload.units is not None else to_decimal(amt / nav, "0.0001")
    realised_pnl = Decimal("0.00")
    if payload.tx_type in ("redemption", "swp"):
        available_units, current_basis, _ = await mutual_fund_position(db, mf.id)
        if units > available_units:
            raise HTTPException(status_code=400, detail=f"Redemption exceeds available units ({available_units})")
        cost_sold = to_decimal(current_basis * units / available_units) if available_units else Decimal("0.00")
        realised_pnl = to_decimal(amt - cost_sold)

    tx = MutualFundTransaction(
        user_id=current_user.id,
        fund_id=mf.id,
        tx_type=payload.tx_type,
        transaction_date=payload.transaction_date,
        amount=amt,
        nav=nav,
        units=units,
        realised_pnl=realised_pnl,
        bank_account_id=payload.bank_account_id,
    )
    db.add(tx)
    await db.flush()

    if payload.bank_account_id and payload.tx_type in ("sip", "lumpsum", "additional"):
        await post_bank_transaction(
            db=db, user_id=current_user.id, bank_account_id=payload.bank_account_id,
            tx_date=payload.transaction_date, direction="debit", amount=amt,
            category_tag="mf_purchase", reference_type="mf_tx", reference_id=tx.id,
            description=f"{payload.tx_type.upper()} in {mf.fund_name}",
        )
    elif payload.bank_account_id and payload.tx_type in ("redemption", "swp"):
        await post_bank_transaction(
            db=db, user_id=current_user.id, bank_account_id=payload.bank_account_id,
            tx_date=payload.transaction_date, direction="credit", amount=amt,
            category_tag="mf_redemption", reference_type="mf_tx", reference_id=tx.id,
            description=f"{payload.tx_type.upper()} from {mf.fund_name}",
        )
    return tx


@router.get("/nps")
async def list_nps(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(NPSAccount).where(NPSAccount.user_id == current_user.id, NPSAccount.is_archived.is_(False)))
    return res.scalars().all()


@router.get("/nps/schemes")
async def list_public_nps_schemes(current_user: User = Depends(get_current_user)):
    try:
        return await fetch_public_nps_schemes()
    except Exception as exc:
        raise HTTPException(status_code=503, detail="NPS public scheme list is unavailable") from exc


@router.post("/nps", status_code=status.HTTP_201_CREATED)
async def create_nps(payload: NPSAccountCreate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if payload.equity_pct + payload.corporate_debt_pct + payload.govt_sec_pct != Decimal("100"):
        raise HTTPException(status_code=422, detail="NPS allocation percentages must total 100")
    values = payload.model_dump()
    scheme_code = values.pop("nps_scheme_code", None)
    nps = NPSAccount(user_id=current_user.id, **values)
    if scheme_code:
        try:
            nav_map, nav_date = await fetch_public_nps_nav_snapshot()
        except Exception as exc:
            raise HTTPException(status_code=503, detail="NPS NAV data is temporarily unavailable") from exc
        nav = nav_map.get(scheme_code)
        if nav is None:
            raise HTTPException(status_code=422, detail="Select an available NPS scheme")
        nps.nps_scheme_code = scheme_code
        nps.current_nav = nav
        nps.nav_date = nav_date
        nps.nps_units = to_decimal(nps.current_corpus / nav, "0.0001") if nav > 0 else Decimal("0.0000")
        nps.last_nav_updated_at = datetime.now(timezone.utc)
    db.add(nps)
    await db.flush()
    return nps


@router.put("/nps/{nps_id}")
async def update_nps_account(nps_id: int, payload: NPSAccountUpdate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(NPSAccount).where(NPSAccount.id == nps_id, NPSAccount.user_id == current_user.id, NPSAccount.is_archived.is_(False)))
    account = res.scalar_one_or_none()
    if not account:
        raise HTTPException(status_code=404, detail="NPS account not found")
    if payload.equity_pct + payload.corporate_debt_pct + payload.govt_sec_pct != Decimal("100"):
        raise HTTPException(status_code=422, detail="NPS allocation percentages must total 100")
    account.pension_fund_manager = payload.pension_fund_manager
    account.equity_pct, account.corporate_debt_pct, account.govt_sec_pct = payload.equity_pct, payload.corporate_debt_pct, payload.govt_sec_pct
    if payload.nps_scheme_code and payload.nps_scheme_code != account.nps_scheme_code:
        nav_map, nav_date = await fetch_public_nps_nav_snapshot()
        nav = nav_map.get(payload.nps_scheme_code)
        if nav is None:
            raise HTTPException(status_code=422, detail="NPS scheme code has no available NAV")
        account.nps_scheme_code = payload.nps_scheme_code
        account.current_nav = nav
        account.nav_date = nav_date
        account.nps_units = to_decimal(account.current_corpus / nav, "0.0001") if nav > 0 else Decimal("0.0000")
        account.last_nav_updated_at = datetime.now(timezone.utc)
    return account


@router.delete("/nps/{nps_id}")
async def archive_nps_account(nps_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(NPSAccount).where(NPSAccount.id == nps_id, NPSAccount.user_id == current_user.id, NPSAccount.is_archived.is_(False)))
    account = res.scalar_one_or_none()
    if not account:
        raise HTTPException(status_code=404, detail="NPS account not found")
    account.is_archived = True
    return {"message": "NPS account archived"}


@router.post("/nps/{nps_id}/contributions", status_code=status.HTTP_201_CREATED)
async def add_nps_contribution(
    nps_id: int,
    payload: NPSContributionCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(NPSAccount).where(NPSAccount.id == nps_id, NPSAccount.user_id == current_user.id))
    nps = res.scalar_one_or_none()
    if not nps:
        raise HTTPException(status_code=404, detail="NPS account not found")

    total_amt = to_decimal(payload.employee_amount + payload.employer_amount)
    c = NPSContribution(
        user_id=current_user.id,
        nps_account_id=nps.id,
        contribution_date=payload.contribution_date,
        tx_type=payload.tx_type,
        employee_amount=to_decimal(payload.employee_amount),
        employer_amount=to_decimal(payload.employer_amount),
        nav=payload.nav,
        bank_account_id=payload.bank_account_id,
    )
    db.add(c)
    await db.flush()

    if payload.tx_type == "contribution":
        nps.total_contributed = to_decimal(nps.total_contributed + total_amt)
        nps.current_corpus = to_decimal(nps.current_corpus + total_amt)
        if nps.nps_scheme_code and nps.current_nav and nps.current_nav > 0:
            nps.nps_units = to_decimal((nps.nps_units or Decimal("0")) + total_amt / nps.current_nav, "0.0001")
        if payload.bank_account_id and payload.employee_amount > 0:
            await post_bank_transaction(
                db=db, user_id=current_user.id, bank_account_id=payload.bank_account_id,
                tx_date=payload.contribution_date, direction="debit", amount=to_decimal(payload.employee_amount),
                category_tag="nps_contribution", reference_type="nps_contribution", reference_id=c.id,
                description=f"NPS {nps.tier} contribution",
            )
    else:
        if total_amt <= 0 or total_amt > nps.current_corpus:
            raise HTTPException(status_code=400, detail="Withdrawal must be positive and cannot exceed the current NPS corpus")
        nps.current_corpus = to_decimal(nps.current_corpus - total_amt)
        if nps.nps_scheme_code and nps.current_nav and nps.current_nav > 0:
            nps.nps_units = to_decimal(max(Decimal("0"), (nps.nps_units or Decimal("0")) - total_amt / nps.current_nav), "0.0001")
        if payload.bank_account_id:
            await post_bank_transaction(db=db, user_id=current_user.id, bank_account_id=payload.bank_account_id, tx_date=payload.contribution_date, direction="credit", amount=total_amt, category_tag="nps_withdrawal", reference_type="nps_contribution", reference_id=c.id, description=f"NPS {nps.tier} withdrawal")
    return c


@router.get("/bonds")
async def list_bonds(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(Bond).where(Bond.user_id == current_user.id, Bond.is_archived.is_(False)))
    return res.scalars().all()


@router.post("/bonds", status_code=status.HTTP_201_CREATED)
async def create_bond(payload: BondCreate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    p = to_decimal(payload.principal)
    bond = Bond(
        user_id=current_user.id,
        bond_name=payload.bond_name,
        issuer=payload.issuer,
        principal=p,
        outstanding_principal=p,
        interest_rate=to_decimal(payload.interest_rate, "0.0001"),
        purchase_date=payload.purchase_date,
        maturity_date=payload.maturity_date,
        interest_frequency=payload.interest_frequency,
        expected_interest=to_decimal(payload.expected_interest),
    )
    db.add(bond)
    await db.flush()

    if payload.bank_account_id:
        await post_bank_transaction(
            db=db, user_id=current_user.id, bank_account_id=payload.bank_account_id,
            tx_date=payload.purchase_date, direction="debit", amount=p,
            category_tag="bond_purchase", reference_type="bond", reference_id=bond.id,
            description=f"Bond purchase: {bond.bond_name}",
        )
    return bond


@router.put("/bonds/{bond_id}")
async def update_bond(bond_id: int, payload: BondUpdate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(Bond).where(Bond.id == bond_id, Bond.user_id == current_user.id, Bond.is_archived.is_(False)))
    bond = res.scalar_one_or_none()
    if not bond:
        raise HTTPException(status_code=404, detail="Bond not found")
    bond.bond_name, bond.issuer = payload.bond_name, payload.issuer
    bond.interest_rate, bond.maturity_date = to_decimal(payload.interest_rate, "0.0001"), payload.maturity_date
    return bond


@router.delete("/bonds/{bond_id}")
async def archive_bond(bond_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(Bond).where(Bond.id == bond_id, Bond.user_id == current_user.id, Bond.is_archived.is_(False)))
    bond = res.scalar_one_or_none()
    if not bond:
        raise HTTPException(status_code=404, detail="Bond not found")
    bond.is_archived = True
    return {"message": "Bond archived"}


@router.post("/bonds/{bond_id}/interest")
async def record_bond_interest(
    bond_id: int,
    payload: BondInterestInput,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Bond Interest Rule: Bank increases, Other Income increases, Bond principal unchanged."""
    res = await db.execute(select(Bond).where(Bond.id == bond_id, Bond.user_id == current_user.id))
    bond = res.scalar_one_or_none()
    if not bond:
        raise HTTPException(status_code=404, detail="Bond not found")

    amt = to_decimal(payload.amount)
    bip = BondInterestPayment(
        user_id=current_user.id,
        bond_id=bond.id,
        payment_date=payload.payment_date,
        amount=amt,
        tds=to_decimal(payload.tds),
        bank_account_id=payload.bank_account_id,
    )
    db.add(bip)
    await db.flush()

    bond.actual_interest_received = to_decimal(bond.actual_interest_received + amt)
    await record_income_event(
        db=db,
        user_id=current_user.id,
        income_type="bond_interest",
        source=bond.bond_name,
        amount=amt,
        tds=payload.tds,
        income_date=payload.payment_date,
        status_val="received",
        bank_account_id=payload.bank_account_id,
        reference_type="bond_interest",
        reference_id=bip.id,
    )
    return {"bond": bond, "interest_payment": bip}


@router.post("/bonds/{bond_id}/repay-principal")
async def repay_bond_principal(
    bond_id: int,
    payload: BondPrincipalRepayInput,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Bond Principal Rule: Reduce active bond investment, credit bank account, DO NOT count as income."""
    res = await db.execute(select(Bond).where(Bond.id == bond_id, Bond.user_id == current_user.id))
    bond = res.scalar_one_or_none()
    if not bond:
        raise HTTPException(status_code=404, detail="Bond not found")

    amt = to_decimal(payload.amount)
    if amt > bond.outstanding_principal:
        raise HTTPException(status_code=400, detail="Repayment exceeds outstanding bond principal")

    rep = BondPrincipalRepayment(
        user_id=current_user.id,
        bond_id=bond.id,
        repayment_date=payload.repayment_date,
        amount=amt,
        bank_account_id=payload.bank_account_id,
    )
    db.add(rep)
    await db.flush()

    bond.principal_returned = to_decimal(bond.principal_returned + amt)
    bond.outstanding_principal = to_decimal(bond.outstanding_principal - amt)
    if bond.outstanding_principal == Decimal("0.00"):
        bond.status = "matured"

    if payload.bank_account_id:
        await post_bank_transaction(
            db=db, user_id=current_user.id, bank_account_id=payload.bank_account_id,
            tx_date=payload.repayment_date, direction="credit", amount=amt,
            category_tag="bond_principal", reference_type="bond_principal", reference_id=rep.id,
            description=f"Bond principal returned: {bond.bond_name}",
        )
    return {"bond": bond, "repayment": rep}


@router.get("/fixed-deposits")
async def list_fds(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(FixedDeposit).where(FixedDeposit.user_id == current_user.id, FixedDeposit.is_archived.is_(False)))
    return res.scalars().all()


@router.post("/fixed-deposits", status_code=status.HTTP_201_CREATED)
async def create_fd(payload: FDCreate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    p = to_decimal(payload.principal)
    fd = FixedDeposit(
        user_id=current_user.id,
        bank_name=payload.bank_name,
        fd_number=payload.fd_number,
        principal=p,
        interest_rate=to_decimal(payload.interest_rate, "0.0001"),
        start_date=payload.start_date,
        maturity_date=payload.maturity_date,
        maturity_amount=to_decimal(payload.maturity_amount),
        current_value=p,
        is_tax_saver=payload.is_tax_saver,
    )
    db.add(fd)
    await db.flush()
    if payload.bank_account_id:
        await post_bank_transaction(
            db=db, user_id=current_user.id, bank_account_id=payload.bank_account_id,
            tx_date=payload.start_date, direction="debit", amount=p,
            category_tag="fd_creation", reference_type="fixed_deposit", reference_id=fd.id,
            description=f"FD created: {fd.bank_name}",
        )
    return fd


@router.get("/recurring-deposits")
async def list_rds(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(RecurringDeposit).where(RecurringDeposit.user_id == current_user.id, RecurringDeposit.is_archived.is_(False)))
    return res.scalars().all()


@router.post("/recurring-deposits", status_code=status.HTTP_201_CREATED)
async def create_rd(payload: RDCreate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    rd = RecurringDeposit(user_id=current_user.id, **payload.model_dump())
    db.add(rd)
    await db.flush()
    return rd


@router.get("/other")
async def list_other_investments(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(Investment).where(Investment.user_id == current_user.id, Investment.is_archived.is_(False)))
    return res.scalars().all()


@router.post("/other", status_code=status.HTTP_201_CREATED)
async def create_other_investment(
    payload: GenericInvestmentCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    values = payload.model_dump()
    asset_class = values["asset_class"]
    if asset_class == "ppf" and values.get("interest_rate") is None:
        raise HTTPException(status_code=422, detail="PPF interest rate (% p.a.) is required")
    if asset_class == "etf":
        if not values.get("symbol") or not values.get("units") or not values.get("unit_price"):
            raise HTTPException(status_code=422, detail="Select an ETF and enter units and purchase price per unit")
        values["invested_amount"] = to_decimal(values["units"] * values["unit_price"])
        values["current_value"] = values["invested_amount"]
    if asset_class == "gold":
        if values.get("gold_karat") not in (18, 22, 24) or not values.get("units") or not values.get("unit_price"):
            raise HTTPException(status_code=422, detail="Select 18K, 22K, or 24K and enter grams and purchase price per gram")
        values["invested_amount"] = to_decimal(values["units"] * values["unit_price"])
        values["current_value"] = values["invested_amount"]
    inv = Investment(user_id=current_user.id, **values)
    db.add(inv)
    await db.flush()
    return inv

