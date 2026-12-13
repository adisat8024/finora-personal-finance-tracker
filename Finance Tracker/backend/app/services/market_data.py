"""Market Data Provider Abstraction with caching, rate limiting, and manual fallback.

Never fabricates market prices or NAVs. Returns cached or live data when available,
or signals that manual price entry is required when external APIs are unavailable.
"""
import csv
import io
import zipfile
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import IST, get_settings, to_decimal
from app.models.user import MarketDataCache
from app.models.investments import Investment, MutualFund, NPSAccount, StockHolding

settings = get_settings()
_nse_snapshot_cache: tuple[dict[str, Decimal], date, list[dict[str, str]]] | None = None
_nse_snapshot_fetched_at: datetime | None = None
_amfi_snapshot_cache: dict[str, dict] | None = None
_amfi_snapshot_fetched_at: datetime | None = None
_nps_schemes_cache: list[dict[str, str]] | None = None
_nps_schemes_fetched_at: datetime | None = None
_gold_price_cache: tuple[dict[int, Decimal], date | None] | None = None
_gold_price_fetched_at: datetime | None = None


async def fetch_public_india_gold_prices() -> tuple[dict[int, Decimal], date | None]:
    """Fetch generic India per-gram market estimates; no portfolio data is sent."""
    global _gold_price_cache, _gold_price_fetched_at
    now = datetime.now(timezone.utc)
    if _gold_price_cache and _gold_price_fetched_at and now - _gold_price_fetched_at < timedelta(hours=12):
        return _gold_price_cache
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get("https://goldprice.earth/api/price/IND")
        response.raise_for_status()
    body = response.json()
    def value(*keys):
        for key in keys:
            item = body.get(key)
            if isinstance(item, dict):
                item = item.get("market") or item.get("price")
            if item is not None:
                try:
                    parsed = to_decimal(item, "0.01")
                    if parsed > 0:
                        return parsed
                except Exception:
                    pass
        return None
    price24 = value("per_gram_24k", "per_gram_24k_market", "24k_per_gram_market")
    price22 = value("per_gram_22k_market", "per_gram_22k", "22k_per_gram_market")
    if price24 is None:
        raise ValueError("India 24K gold price missing from provider response")
    prices = {24: price24, 18: to_decimal(price24 * Decimal("0.75"))}
    if price22 is not None:
        prices[22] = price22
    updated = body.get("updated") or body.get("date")
    price_date = None
    if updated:
        try:
            price_date = datetime.fromisoformat(str(updated).replace("Z", "+00:00")).date()
        except ValueError:
            price_date = parse_provider_date(str(updated))
    _gold_price_cache = (prices, price_date or datetime.now(IST).date())
    _gold_price_fetched_at = now
    return _gold_price_cache


async def fetch_public_nps_nav_snapshot() -> tuple[dict[str, Decimal], date | None]:
    """Fetch a market-wide public NAV list; no user's scheme code is sent to the provider."""
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get("https://npsnav.in/api/latest-min")
        response.raise_for_status()
    body = response.json()
    navs: dict[str, Decimal] = {}
    for row in body.get("data", []) if isinstance(body, dict) else []:
        if isinstance(row, (list, tuple)) and len(row) >= 2:
            try:
                value = to_decimal(row[1], "0.0001")
                if value > 0:
                    navs[str(row[0]).strip()] = value
            except Exception:
                continue
    metadata = body.get("metadata", {}) if isinstance(body, dict) else {}
    return navs, parse_provider_date(metadata.get("lastUpdated"))


def parse_provider_date(value: str | None) -> date | None:
    if not value:
        return None
    for pattern in ("%d-%b-%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(value.strip(), pattern).date()
        except ValueError:
            continue
    return None


async def fetch_public_nps_schemes() -> list[dict[str, str]]:
    """Get public NPS scheme labels/codes for local user selection."""
    global _nps_schemes_cache, _nps_schemes_fetched_at
    now = datetime.now(timezone.utc)
    if _nps_schemes_cache is not None and _nps_schemes_fetched_at and now - _nps_schemes_fetched_at < timedelta(hours=12):
        return _nps_schemes_cache
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get("https://npsnav.in/api/schemes")
        response.raise_for_status()
    body = response.json()
    rows = body.get("data", []) if isinstance(body, dict) else []
    _nps_schemes_cache = [{"scheme_code": str(row[0]), "scheme_name": str(row[1])} for row in rows if isinstance(row, (list, tuple)) and len(row) >= 2]
    _nps_schemes_fetched_at = now
    return _nps_schemes_cache


async def fetch_public_nse_bhavcopy() -> tuple[dict[str, Decimal], date | None, list[dict[str, str]]]:
    """Download/cache NSE's whole daily UDiFF file; portfolio matching stays local."""
    global _nse_snapshot_cache, _nse_snapshot_fetched_at
    now = datetime.now(timezone.utc)
    if _nse_snapshot_cache and _nse_snapshot_fetched_at and now - _nse_snapshot_fetched_at < timedelta(hours=12):
        return _nse_snapshot_cache
    today = datetime.now(IST).date()
    headers = {"User-Agent": "Mozilla/5.0 WealthPulse/1.0", "Accept": "*/*"}
    async with httpx.AsyncClient(timeout=30.0, follow_redirects=True, headers=headers) as client:
        for offset in range(8):
            trading_day = today - timedelta(days=offset)
            url = f"https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{trading_day:%Y%m%d}_F_0000.csv.zip"
            try:
                response = await client.get(url)
                if response.status_code != 200 or not response.content.startswith(b"PK"):
                    continue
                with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
                    csv_name = next((name for name in archive.namelist() if name.lower().endswith(".csv")), None)
                    if not csv_name:
                        continue
                    reader = csv.DictReader(io.StringIO(archive.read(csv_name).decode("utf-8-sig", errors="replace")))
                    prices: dict[str, Decimal] = {}
                    instruments: dict[str, dict[str, str]] = {}
                    for row in reader:
                        symbol = (row.get("TckrSymb") or row.get("SYMBOL") or "").strip().upper()
                        series = (row.get("SctySrs") or row.get("SERIES") or "EQ").strip().upper()
                        close = (row.get("ClsPric") or row.get("CLOSE") or "").strip()
                        if symbol and series == "EQ" and close:
                            try:
                                prices[symbol] = to_decimal(close, "0.0001")
                                instruments[symbol] = {
                                    "symbol": symbol,
                                    "company_name": (row.get("FinInstrmNm") or row.get("TckrSymb") or symbol).strip(),
                                }
                            except Exception:
                                pass
                    if prices:
                        _nse_snapshot_cache = (prices, trading_day, list(instruments.values()))
                        _nse_snapshot_fetched_at = now
                        return _nse_snapshot_cache
            except (httpx.HTTPError, zipfile.BadZipFile, OSError):
                continue
    return {}, None, []


async def refresh_user_daily_prices(db: AsyncSession, user_id: int) -> dict:
    """Refresh this portfolio from free daily public snapshots, with daily per-asset caching."""
    now = datetime.now(timezone.utc)
    today = datetime.now(IST).date()
    stocks = (await db.execute(select(StockHolding).where(StockHolding.user_id == user_id, StockHolding.is_archived.is_(False)))).scalars().all()
    funds = (await db.execute(select(MutualFund).where(MutualFund.user_id == user_id, MutualFund.is_archived.is_(False)))).scalars().all()
    nps = (await db.execute(select(NPSAccount).where(NPSAccount.user_id == user_id, NPSAccount.is_archived.is_(False), NPSAccount.nps_scheme_code.is_not(None)))).scalars().all()
    other_assets = (await db.execute(select(Investment).where(Investment.user_id == user_id, Investment.is_archived.is_(False), Investment.asset_class.in_(["etf", "gold"])))).scalars().all()

    stale_stocks = [s for s in stocks if not s.last_price_updated_at or s.last_price_updated_at.astimezone(IST).date() < today]
    stale_etfs = [a for a in other_assets if a.asset_class == "etf" and a.symbol and a.units and (not a.price_date or a.price_date < today)]
    provider_errors: list[str] = []
    try:
        close_map, close_date, _ = await fetch_public_nse_bhavcopy() if (stale_stocks or stale_etfs) else ({}, None, [])
    except Exception:
        close_map, close_date, _ = {}, None, []
        provider_errors.append("NSE")
    changed_stocks = 0
    for stock in stale_stocks:
        close = close_map.get(stock.symbol.upper())
        if close is not None:
            stock.previous_close = stock.current_price
            stock.current_price = close
            stock.last_price_updated_at = now
            stock.market_price_date = close_date
            changed_stocks += 1

    changed_etfs = 0
    for investment in stale_etfs:
        close = close_map.get(investment.symbol.upper())
        if close is not None:
            investment.unit_price = close
            investment.current_value = to_decimal(investment.units * close)
            investment.price_date = close_date
            changed_etfs += 1

    stale_gold = [a for a in other_assets if a.asset_class == "gold" and a.units and a.gold_karat in (18, 22, 24) and (not a.price_date or a.price_date < today)]
    changed_gold = 0
    if stale_gold:
        try:
            gold_prices, gold_date = await fetch_public_india_gold_prices()
            for investment in stale_gold:
                price = gold_prices.get(investment.gold_karat)
                if price is not None:
                    investment.unit_price = price
                    investment.current_value = to_decimal(investment.units * price)
                    investment.price_date = gold_date
                    changed_gold += 1
        except Exception:
            provider_errors.append("GoldPrice.Earth")

    stale_funds = [f for f in funds if f.amfi_scheme_code and (not f.last_nav_updated_at or f.last_nav_updated_at.astimezone(IST).date() < today)]
    try:
        nav_map = await fetch_amfi_latest_navs() if stale_funds else {}
    except Exception:
        nav_map = {}
        provider_errors.append("AMFI")
    changed_funds = 0
    for fund in stale_funds:
        quote = nav_map.get(fund.amfi_scheme_code.strip())
        if quote:
            fund.current_nav = quote["price"]
            fund.last_nav_updated_at = now
            fund.nav_date = quote["date"]
            changed_funds += 1

    stale_nps = [a for a in nps if not a.last_nav_updated_at or a.last_nav_updated_at.astimezone(IST).date() < today]
    try:
        nps_map, nps_date = await fetch_public_nps_nav_snapshot() if stale_nps else ({}, None)
    except Exception:
        nps_map, nps_date = {}, None
        provider_errors.append("NPSNAV")
    changed_nps = 0
    for account in stale_nps:
        nav = nps_map.get(account.nps_scheme_code.strip())
        if nav is not None:
            account.current_nav = nav
            account.last_nav_updated_at = now
            account.nav_date = nps_date
            if account.nps_units is not None:
                account.current_corpus = to_decimal(account.nps_units * nav)
            changed_nps += 1

    await db.flush()
    return {"stocks_updated": changed_stocks, "stock_price_date": close_date.isoformat() if close_date else None,
            "etfs_updated": changed_etfs, "gold_updated": changed_gold,
            "mutual_funds_updated": changed_funds, "nps_updated": changed_nps, "updated_at": now.isoformat(), "provider_errors": provider_errors}


async def fetch_amfi_nav_by_code(db: AsyncSession, scheme_code: str) -> Optional[dict]:
    """Fetch NAV from AMFI public NAVAll.txt feed with caching & graceful fallback."""
    now = datetime.now(timezone.utc)
    cached_res = await db.execute(
        select(MarketDataCache).where(
            MarketDataCache.asset_type == "mutual_fund",
            MarketDataCache.symbol == scheme_code,
        )
    )
    cached = cached_res.scalar_one_or_none()
    if cached and (now - cached.last_fetched_at) < timedelta(seconds=settings.AMFI_CACHE_TTL_SECONDS):
        return {
            "symbol": cached.symbol,
            "name": cached.name,
            "price": cached.current_price,
            "source": cached.source,
            "last_updated": cached.last_fetched_at,
        }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(settings.AMFI_NAV_URL)
            resp.raise_for_status()
            for line in resp.text.splitlines():
                parts = line.split(";")
                if len(parts) >= 8 and parts[0].strip() == scheme_code.strip():
                    nav_val = to_decimal(parts[6].strip(), "0.0001")
                    name = parts[3].strip()
                    nav_date = parse_provider_date(parts[7].strip())
                    if cached:
                        cached.current_price = nav_val
                        cached.name = name
                        cached.source = "amfi"
                        cached.last_fetched_at = now
                    else:
                        cached = MarketDataCache(
                            asset_type="mutual_fund",
                            symbol=scheme_code,
                            name=name,
                            current_price=nav_val,
                            source="amfi",
                            last_fetched_at=now,
                        )
                        db.add(cached)
                    await db.flush()
                    return {
                        "symbol": scheme_code,
                        "name": name,
                        "price": nav_val,
                        "source": "amfi",
                        "last_updated": now,
                        "nav_date": nav_date,
                    }
    except Exception:
        if cached:
            return {
                "symbol": cached.symbol,
                "name": cached.name,
                "price": cached.current_price,
                "source": f"{cached.source} (cached)",
                "last_updated": cached.last_fetched_at,
            }
    return None


async def fetch_amfi_latest_navs() -> dict[str, dict]:
    """Download AMFI's public complete NAV report once; identify schemes locally."""
    global _amfi_snapshot_cache, _amfi_snapshot_fetched_at
    now = datetime.now(timezone.utc)
    if _amfi_snapshot_cache is not None and _amfi_snapshot_fetched_at and now - _amfi_snapshot_fetched_at < timedelta(hours=12):
        return _amfi_snapshot_cache
    async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
        response = await client.get(settings.AMFI_NAV_URL)
        response.raise_for_status()
    result: dict[str, dict] = {}
    current_amc = ""
    for line in response.text.splitlines():
        fields = line.split(";")
        if len(fields) < 8 or not fields[0].strip().isdigit():
            heading = line.strip()
            if heading.casefold().endswith("mutual fund") and not heading.casefold().startswith("open ended"):
                current_amc = heading[:-len("Mutual Fund")].strip()
            continue
        try:
            nav = to_decimal(fields[6].strip(), "0.0001")
        except Exception:
            continue
        if nav > 0:
            plan = fields[4].strip()
            option = fields[5].strip()
            _option_type = "IDCW" if any(word in option.upper() for word in ("IDCW", "DIVIDEND", "PAYOUT")) else "Growth"
            result[fields[0].strip()] = {
                "name": fields[3].strip(), "price": nav, "date": parse_provider_date(fields[7].strip()),
                "plan_type": "Direct" if "DIRECT" in plan.upper() else "Regular",
                "option_type": _option_type,
                "amc": current_amc,
            }
    _amfi_snapshot_cache = result
    _amfi_snapshot_fetched_at = now
    return result


async def search_public_amfi_schemes(query: str) -> list[dict]:
    """Search the downloaded full AMFI list locally, never forwarding search terms."""
    schemes = await fetch_amfi_latest_navs()
    needle = query.strip().casefold()
    matches = [
        {"scheme_code": code, **details}
        for code, details in schemes.items()
        if not needle or needle in code.casefold() or needle in details["name"].casefold()
    ]
    matches.sort(key=lambda item: (not item["scheme_code"].casefold().startswith(needle), item["name"].casefold()))
    return matches[:30]


async def set_manual_market_price(
    db: AsyncSession,
    asset_type: str,
    symbol: str,
    name: str,
    price: Decimal,
    previous_close: Optional[Decimal] = None,
) -> MarketDataCache:
    now = datetime.now(timezone.utc)
    res = await db.execute(
        select(MarketDataCache).where(
            MarketDataCache.asset_type == asset_type,
            MarketDataCache.symbol == symbol.upper(),
        )
    )
    cached = res.scalar_one_or_none()
    if cached:
        cached.current_price = to_decimal(price, "0.0001")
        if previous_close is not None:
            cached.previous_close = to_decimal(previous_close, "0.0001")
        cached.source = "manual"
        cached.last_fetched_at = now
    else:
        cached = MarketDataCache(
            asset_type=asset_type,
            symbol=symbol.upper(),
            name=name,
            current_price=to_decimal(price, "0.0001"),
            previous_close=to_decimal(previous_close, "0.0001") if previous_close is not None else None,
            source="manual",
            last_fetched_at=now,
        )
        db.add(cached)
    await db.flush()
    return cached
