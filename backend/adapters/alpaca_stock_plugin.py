"""Free Alpaca IEX US Stock & Crypto-Proxy (COIN/MSTR) market data adapter."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import logging
import time
import xml.etree.ElementTree as ET
from urllib.parse import quote_plus

import httpx

from adapters.cex_plugin import (
    CexMarketSnapshot,
    GOOGLE_NEWS_RSS_BASE,
    TrendDirection,
    classify_trend,
    compute_atr_pct,
    compute_ema,
    compute_rsi,
)
from adapters.edgar_plugin import EdgarIntelPlugin
from adapters.models import MarketQuote, utc_now_iso

logger = logging.getLogger(__name__)

ALPACA_DATA_BASE = "https://data.alpaca.markets/v2"
ALPACA_PAPER_CLOCK_URL = "https://paper-api.alpaca.markets/v2/clock"
ALPACA_LIVE_CLOCK_URL = "https://api.alpaca.markets/v2/clock"


def is_us_stock_symbol(symbol: str) -> bool:
    """Return True for US stock tickers (e.g. NVDA, COIN) vs crypto pairs (BTC/USDT) or PM."""
    cleaned = symbol.strip().upper()
    return bool(cleaned) and "/" not in cleaned and not cleaned.startswith("PM-")


class AlpacaStockPlugin:
    """Async free IEX US stock market-data & market-hours adapter using Alpaca keys."""

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        is_live: bool,
        timeout_sec: float = 15.0,
        edgar: EdgarIntelPlugin | None = None,
    ) -> None:
        self._api_key = api_key.strip()
        self._api_secret = api_secret.strip()
        self._edgar = edgar
        self._clock_url = ALPACA_LIVE_CLOCK_URL if is_live else ALPACA_PAPER_CLOCK_URL
        self._client = httpx.AsyncClient(
            timeout=timeout_sec,
            headers={
                "APCA-API-KEY-ID": self._api_key,
                "APCA-API-SECRET-KEY": self._api_secret,
                "Accept": "application/json",
            },
        )
        self._http = httpx.AsyncClient(
            timeout=6.0,
            headers={"User-Agent": "Mozilla/5.0 (compatible; AgenticTradingDesk/0.5)"},
            follow_redirects=True,
        )
        self._clock_cache: tuple[float, bool] | None = None
        self._yf_bars_cache: dict[tuple[str, str], tuple[float, list[list[float]]]] = {}

    @property
    def enabled(self) -> bool:
        return bool(self._api_key and self._api_secret)

    async def close(self) -> None:
        await self._client.aclose()
        await self._http.aclose()

    async def is_market_open(self) -> bool:
        """Check whether US equity regular market is currently open (60s cache)."""
        if not self.enabled:
            return False
        now = time.monotonic()
        if self._clock_cache is not None and (now - self._clock_cache[0]) < 60.0:
            return self._clock_cache[1]
        try:
            resp = await self._client.get(self._clock_url, timeout=6.0)
            if resp.status_code != 200:
                return False
            is_open = bool(resp.json().get("is_open", False))
            self._clock_cache = (now, is_open)
            return is_open
        except Exception as exc:
            logger.debug("Alpaca clock check skipped", extra={"error": str(exc)})
            return False

    async def fetch_ticker_quotes(self, symbols: list[str]) -> list[MarketQuote]:
        """Batch-fetch live IEX quotes for US stock symbols in a single HTTP request."""
        if not self.enabled or not symbols:
            return []
        joined = ",".join(s.strip().upper() for s in symbols if s.strip())
        resp = await self._client.get(
            f"{ALPACA_DATA_BASE}/stocks/snapshots",
            params={"symbols": joined, "feed": "iex"},
        )
        if resp.status_code != 200:
            return []
        data = resp.json()
        now = utc_now_iso()
        quotes: list[MarketQuote] = []
        for sym in symbols:
            key = sym.strip().upper()
            item = data.get(key)
            if not isinstance(item, dict):
                continue
            latest_trade = item.get("latestTrade") or {}
            daily_bar = item.get("dailyBar") or {}
            prev_bar = item.get("prevDailyBar") or {}
            price = float(latest_trade.get("p") or daily_bar.get("c") or prev_bar.get("c") or 0.0)
            if price <= 0:
                continue
            prev_close = float(prev_bar.get("c") or price)
            change_pct = round(((price - prev_close) / prev_close) * 100.0, 2) if prev_close > 0 else 0.0
            high_24h = float(daily_bar.get("h") or price)
            low_24h = float(daily_bar.get("l") or price)
            quotes.append(
                MarketQuote(
                    exchange="alpaca-stock",
                    symbol=key,
                    price=round(price, 2),
                    change_24h_pct=change_pct,
                    high_24h=round(high_24h, 2),
                    low_24h=round(low_24h, 2),
                    updated_at=now,
                )
            )
        return quotes

    async def fetch_last_price(self, symbol: str) -> float:
        quotes = await self.fetch_ticker_quotes([symbol])
        if not quotes:
            raise RuntimeError(f"No Alpaca IEX quote returned for {symbol}")
        return quotes[0].price

    async def _fetch_bars(self, symbol: str, timeframe: str, limit: int) -> list[list[float]]:
        lookback_days = 420 if timeframe == "1Day" else (150 if timeframe == "4Hour" else (45 if timeframe == "1Hour" else 10))
        start_iso = (datetime.now(timezone.utc) - timedelta(days=lookback_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        resp = await self._client.get(
            f"{ALPACA_DATA_BASE}/stocks/{symbol.upper()}/bars",
            params={
                "timeframe": timeframe,
                "start": start_iso,
                "limit": str(limit),
                "feed": "iex",
                "adjustment": "all",
                "sort": "desc",
            },
        )
        bars: list[list[float]] = []
        if resp.status_code == 200:
            raw_bars = resp.json().get("bars") or []
            raw_bars.reverse()
            bars = [
                [0.0, float(b["o"]), float(b["h"]), float(b["l"]), float(b["c"]), float(b["v"])]
                for b in raw_bars
                if isinstance(b, dict) and "c" in b
            ]
        if len(bars) >= min(limit // 2, 60) or timeframe == "15Min":
            return bars
        return await self._fetch_yfinance_bars_fallback(symbol.upper(), timeframe, limit)

    async def _fetch_yfinance_bars_fallback(self, symbol: str, timeframe: str, limit: int) -> list[list[float]]:
        """15-minute cached yfinance OHLCV fallback when free IEX history has sparse older bars."""
        cache_key = (symbol, timeframe)
        now = time.monotonic()
        cached = self._yf_bars_cache.get(cache_key)
        if cached is not None and (now - cached[0]) < 900.0:
            return cached[1]

        def _dl() -> list[list[float]]:
            import yfinance as yf

            if timeframe == "1Day":
                hist = yf.Ticker(symbol).history(period="2y", interval="1d", auto_adjust=True)
            elif timeframe == "4Hour":
                h1 = yf.Ticker(symbol).history(period="1y", interval="1h", auto_adjust=True)
                hist = (
                    h1.resample("4h")
                    .agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"})
                    .dropna()
                    if h1 is not None and not h1.empty
                    else h1
                )
            else:
                hist = yf.Ticker(symbol).history(period="6mo", interval="1h", auto_adjust=True)
            if hist is None or hist.empty:
                return []
            tail = hist.dropna().tail(limit)
            return [
                [0.0, float(r["Open"]), float(r["High"]), float(r["Low"]), float(r["Close"]), float(r["Volume"])]
                for _, r in tail.iterrows()
            ]

        try:
            res = await asyncio.to_thread(_dl)
            self._yf_bars_cache[cache_key] = (now, res)
            return res
        except Exception as exc:
            logger.debug("yfinance bars fallback skipped", extra={"symbol": symbol, "error": str(exc)})
            return []

    async def _fetch_stock_news(self, symbol: str, limit: int) -> tuple[str, ...]:
        url = f"{GOOGLE_NEWS_RSS_BASE}?q={quote_plus(f'{symbol} stock')}&hl=en-US&gl=US&ceid=US:en"
        try:
            resp = await self._http.get(url, timeout=6.0)
            if resp.status_code != 200:
                return ()
            root = ET.fromstring(resp.text)
            headlines: list[str] = []
            for item in root.findall(".//item/title"):
                if item.text and item.text.strip():
                    headlines.append(item.text.strip())
                if len(headlines) >= limit:
                    break
            return tuple(headlines)
        except Exception:
            return ()

    async def fetch_market_snapshot(self, symbol: str) -> CexMarketSnapshot:
        """Build a unified CexMarketSnapshot (15m/1h/4h, ATR, S/R, news) for a US stock."""
        sym = symbol.strip().upper()
        async def _empty_sec() -> None:
            return None

        quotes, bars_15m, bars_1h, bars_4h, bars_1d, headlines, sec_obj = await asyncio.gather(
            self.fetch_ticker_quotes([sym]),
            self._fetch_bars(sym, "15Min", 60),
            self._fetch_bars(sym, "1Hour", 220),
            self._fetch_bars(sym, "4Hour", 220),
            self._fetch_bars(sym, "1Day", 230),
            self._fetch_stock_news(sym, 3),
            self._edgar.fetch_company_intel(sym) if self._edgar is not None else _empty_sec(),
        )
        if not quotes:
            raise RuntimeError(f"Failed to fetch Alpaca stock snapshot for {sym}")
        q = quotes[0]
        last_price = q.price

        closes_15m = [c[4] for c in bars_15m] if bars_15m else [last_price]
        volumes_15m = [c[5] for c in bars_15m] if bars_15m else [1.0]
        change_15m_pct = (
            round(((last_price - closes_15m[-2]) / closes_15m[-2]) * 100.0, 3)
            if len(closes_15m) >= 2 and closes_15m[-2] > 0
            else 0.0
        )
        ema20 = compute_ema(closes_15m[-30:], 20)
        ema50 = compute_ema(closes_15m, 50)
        rsi14 = compute_rsi(closes_15m, 14)
        avg_vol = sum(volumes_15m[-20:-1]) / max(1, len(volumes_15m[-20:-1]))
        volume_ratio = round(volumes_15m[-1] / avg_vol, 2) if avg_vol > 0 else 1.0

        closes_1h = [c[4] for c in bars_1h]
        change_1h_pct = (
            round(((last_price - closes_1h[-2]) / closes_1h[-2]) * 100.0, 2)
            if len(closes_1h) >= 2 and closes_1h[-2] > 0
            else 0.0
        )
        closes_4h = [c[4] for c in bars_4h]
        change_4h_pct = (
            round(((last_price - closes_4h[-2]) / closes_4h[-2]) * 100.0, 2)
            if len(closes_4h) >= 2 and closes_4h[-2] > 0
            else 0.0
        )
        trend_4h: TrendDirection = (
            classify_trend(last_price, compute_ema(closes_4h[-20:], 20))
            if len(closes_4h) >= 20
            else "SIDEWAYS"
        )
        ref_bars = bars_4h[-20:] if bars_4h else (bars_15m[-20:] if bars_15m else [])
        support_4h = round(min(c[3] for c in ref_bars), 2) if ref_bars else round(last_price * 0.97, 2)
        resistance_4h = round(max(c[2] for c in ref_bars), 2) if ref_bars else round(last_price * 1.03, 2)
        atr_14_pct = compute_atr_pct(bars_4h if len(bars_4h) >= 15 else bars_15m, 14)

        return CexMarketSnapshot(
            exchange="alpaca-stock",
            symbol=sym,
            price=last_price,
            change_15m_pct=change_15m_pct,
            change_24h_pct=q.change_24h_pct,
            ema20=ema20,
            ema50=ema50,
            rsi14=rsi14,
            volume_ratio=volume_ratio,
            min_notional_usd=max(last_price, 10.0),
            change_1h_pct=change_1h_pct,
            change_4h_pct=change_4h_pct,
            trend_4h=trend_4h,
            support_4h=support_4h,
            resistance_4h=resistance_4h,
            atr_14_pct=atr_14_pct,
            news_headlines=headlines,
            sec_intel=sec_obj.to_prompt_line() if sec_obj is not None else None,
            bars_1h=tuple((c[1], c[2], c[3], c[4]) for c in bars_1h),
            bars_4h=tuple((c[1], c[2], c[3], c[4]) for c in bars_4h),
            bars_1d=tuple((c[1], c[2], c[3], c[4]) for c in bars_1d),
        )
