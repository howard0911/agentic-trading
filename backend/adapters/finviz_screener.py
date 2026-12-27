"""Dynamic US equity momentum screener powered by finvizfinance ($0, 6h cache)."""

from __future__ import annotations

import asyncio
import logging
import time

logger = logging.getLogger(__name__)

SCREENER_CACHE_TTL_SEC = 6 * 3600.0


class FinvizScreenerPlugin:
    """Periodically screens high-liquidity, high-relative-volume US equities via finvizfinance."""

    def __init__(self, enabled: bool = True, max_picks: int = 8) -> None:
        self._enabled = enabled
        self._max_picks = max(1, min(20, max_picks))
        self._cache: tuple[float, list[str]] | None = None

    @property
    def enabled(self) -> bool:
        return self._enabled

    def _screen_sync(self) -> list[str]:
        from finvizfinance.screener.overview import Overview

        screener = Overview()
        screener.set_filter(
            filters_dict={
                "Price": "Over $10",
                "Average Volume": "Over 2M",
                "Relative Volume": "Over 1.5",
                "Country": "USA",
            }
        )
        df = screener.screener_view(order="Relative Volume", ascend=False, limit=self._max_picks * 2, verbose=0)
        if df is None or df.empty or "Ticker" not in df.columns:
            return []

        picks: list[str] = []
        for raw in df["Ticker"].tolist():
            sym = str(raw).strip().upper()
            if sym and sym.isalpha() and 1 <= len(sym) <= 5 and sym not in picks:
                picks.append(sym)
            if len(picks) >= self._max_picks:
                break
        return picks

    async def fetch_dynamic_symbols(self, base_symbols: list[str]) -> list[str]:
        """Return base_symbols merged with up to max_picks freshly screened Finviz tickers."""
        merged = [s.strip().upper() for s in base_symbols if s.strip()]
        if not self._enabled:
            return merged

        now = time.monotonic()
        if self._cache is not None and (now - self._cache[0]) < SCREENER_CACHE_TTL_SEC:
            dynamic = self._cache[1]
        else:
            try:
                dynamic = await asyncio.to_thread(self._screen_sync)
                self._cache = (now, dynamic)
                if dynamic:
                    logger.info("Finviz screener refreshed dynamic US stocks", extra={"symbols": dynamic})
            except Exception as exc:
                logger.warning("Finviz screener failed, using static watchlist", extra={"error": str(exc)})
                dynamic = self._cache[1] if self._cache is not None else []
                self._cache = (now, dynamic)

        for sym in dynamic:
            if sym not in merged:
                merged.append(sym)
        return merged
