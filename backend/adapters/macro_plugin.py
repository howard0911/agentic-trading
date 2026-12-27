"""Free macroeconomic regime plugin (VIX, 10Y Treasury Yield, Fed Funds Rate) via fredapi / yfinance."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass

logger = logging.getLogger(__name__)

MACRO_CACHE_TTL_SEC = 6 * 3600.0


@dataclass(frozen=True)
class MacroSnapshot:
    """Compact US macroeconomic regime summary for crypto, equity, and rate markets."""

    source: str
    vix: float | None
    us10y_yield: float | None
    fed_funds_rate: float | None

    @property
    def regime_label(self) -> str:
        if self.vix is None:
            return "NEUTRAL"
        if self.vix >= 25.0:
            return "RISK_OFF (High Volatility)"
        if self.vix <= 15.0:
            return "RISK_ON (Low Volatility)"
        return "NORMAL"

    def to_prompt_line(self) -> str:
        parts = [f"US Macro Regime ({self.source}, {self.regime_label}):"]
        if self.vix is not None:
            parts.append(f"VIX={self.vix:.2f}")
        if self.us10y_yield is not None:
            parts.append(f"US10Y={self.us10y_yield:.2f}%")
        if self.fed_funds_rate is not None:
            parts.append(f"FedFunds={self.fed_funds_rate:.2f}%")
        return " | ".join(parts)


class MacroIntelPlugin:
    """Async cached macro reader: official FRED API when FRED_API_KEY is set, else yfinance ^VIX/^TNX."""

    def __init__(self, fred_api_key: str = "") -> None:
        self._fred_api_key = fred_api_key.strip()
        self._cache: tuple[float, MacroSnapshot | None] | None = None

    def _fetch_fred_sync(self) -> MacroSnapshot:
        from fredapi import Fred

        fred = Fred(api_key=self._fred_api_key)

        def _latest(series_id: str) -> float | None:
            try:
                s = fred.get_series(series_id).dropna()
                return round(float(s.iloc[-1]), 2) if len(s) > 0 else None
            except Exception as exc:
                logger.debug("FRED series lookup skipped", extra={"series": series_id, "error": str(exc)})
                return None

        return MacroSnapshot(
            source="FRED",
            vix=_latest("VIXCLS"),
            us10y_yield=_latest("DGS10"),
            fed_funds_rate=_latest("DFF"),
        )

    def _fetch_yfinance_sync(self) -> MacroSnapshot:
        import yfinance as yf

        def _last_close(ticker: str, scale: float = 1.0) -> float | None:
            try:
                hist = yf.Ticker(ticker).history(period="5d")
                if hist is not None and not hist.empty and "Close" in hist:
                    val = float(hist["Close"].dropna().iloc[-1])
                    return round(val * scale, 2)
            except Exception as exc:
                logger.debug("yfinance macro fallback skipped", extra={"ticker": ticker, "error": str(exc)})
            return None

        raw_tnx = _last_close("^TNX", 1.0)
        us10y = round(raw_tnx * 0.1, 2) if raw_tnx is not None and raw_tnx > 20.0 else raw_tnx
        return MacroSnapshot(
            source="Market/yfinance",
            vix=_last_close("^VIX", 1.0),
            us10y_yield=us10y,
            fed_funds_rate=None,
        )

    async def fetch_macro_snapshot(self) -> MacroSnapshot | None:
        """Fetch macro snapshot with a 6-hour in-memory cache."""
        now = time.monotonic()
        if self._cache is not None and (now - self._cache[0]) < MACRO_CACHE_TTL_SEC:
            return self._cache[1]

        try:
            snap = (
                await asyncio.to_thread(self._fetch_fred_sync)
                if self._fred_api_key
                else await asyncio.to_thread(self._fetch_yfinance_sync)
            )
            if snap.vix is None and snap.us10y_yield is None and snap.fed_funds_rate is None:
                snap = None
            self._cache = (now, snap)
            return snap
        except Exception as exc:
            logger.debug("Macro snapshot lookup failed", extra={"error": str(exc)})
            self._cache = (now, None)
            return None
