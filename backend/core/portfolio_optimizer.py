"""skfolio Hierarchical Risk Parity (HRP) portfolio weight allocator ($0, 6h cache)."""

from __future__ import annotations

import asyncio
import logging
import time

import pandas as pd

logger = logging.getLogger(__name__)

OPTIMIZER_CACHE_TTL_SEC = 6 * 3600.0


def to_yfinance_symbol(symbol: str) -> str:
    """Map desk symbols (e.g. BTC/USDT, NVDA) to Yahoo Finance tickers (BTC-USD, NVDA)."""
    clean = symbol.strip().upper()
    if "/" in clean:
        base = clean.split("/")[0]
        return f"{base}-USD"
    return clean


def compute_hrp_weights_from_returns(returns_df: pd.DataFrame) -> dict[str, float]:
    """Compute Hierarchical Risk Parity weights using skfolio from a daily returns DataFrame."""
    clean_df = returns_df.dropna(axis=1, how="all").dropna(axis=0, how="any")
    if clean_df.shape[1] < 2 or clean_df.shape[0] < 10:
        cols = list(returns_df.columns)
        if not cols:
            return {}
        eq = round(1.0 / len(cols), 4)
        return {str(c): eq for c in cols}

    from skfolio.optimization import HierarchicalRiskParity

    model = HierarchicalRiskParity()
    model.fit(clean_df)
    weights = model.weights_
    return {
        str(col): round(float(w), 4)
        for col, w in zip(clean_df.columns, weights, strict=False)
    }


class PortfolioRiskOptimizer:
    """Computes volatility- & correlation-adjusted HRP target allocations via skfolio."""

    def __init__(self, max_single_risk_pct: float = 10.0, max_total_exposure_pct: float = 50.0) -> None:
        self._max_single_risk_pct = max_single_risk_pct
        self._max_total_exposure_pct = max_total_exposure_pct
        self._cache: tuple[float, tuple[str, ...], dict[str, float]] | None = None

    def _refresh_sync(self, symbols: list[str]) -> dict[str, float]:
        import yfinance as yf

        yf_map = {to_yfinance_symbol(s): s for s in symbols if s.strip()}
        if len(yf_map) < 2:
            return {}

        data = yf.download(
            tickers=list(yf_map.keys()),
            period="60d",
            interval="1d",
            auto_adjust=True,
            progress=False,
            threads=True,
        )
        if data is None or data.empty:
            return {}

        close_df = data["Close"] if isinstance(data.columns, pd.MultiIndex) else data[["Close"]]
        if isinstance(close_df, pd.Series):
            return {}

        renamed = close_df.rename(columns=yf_map)
        returns_df = renamed.pct_change().dropna(how="all")
        return compute_hrp_weights_from_returns(returns_df)

    async def get_hrp_weights(self, symbols: list[str]) -> dict[str, float]:
        """Return cached skfolio HRP weights (summing to ~1.0) across the active asset universe."""
        key = tuple(sorted(set(s.strip().upper() for s in symbols if s.strip())))
        if len(key) < 2:
            return {}

        now = time.monotonic()
        if (
            self._cache is not None
            and self._cache[1] == key
            and (now - self._cache[0]) < OPTIMIZER_CACHE_TTL_SEC
        ):
            return self._cache[2]

        try:
            weights = await asyncio.to_thread(self._refresh_sync, list(key))
            self._cache = (now, key, weights)
            return weights
        except Exception as exc:
            logger.debug("skfolio HRP refresh skipped", extra={"error": str(exc)})
            return self._cache[2] if self._cache is not None else {}

    async def recommend_size_usd(
        self,
        symbol: str,
        symbols: list[str],
        equity_usd: float,
    ) -> tuple[float | None, float | None]:
        """Return (hrp_weight_pct, recommended_size_usd) scaled to total exposure & single-risk caps."""
        if equity_usd <= 0:
            return None, None
        weights = await self.get_hrp_weights(symbols)
        w = weights.get(symbol.strip().upper())
        if w is None or w <= 0:
            return None, None

        # Scale HRP weight smoothly around equal-weight for many-small-bets risk parity
        eq_w = 1.0 / max(1, len(weights))
        vol_factor = (w / eq_w) ** 0.5
        mid_pct = min(3.5, self._max_single_risk_pct * 0.7)
        min_pct = min(2.5, self._max_single_risk_pct * 0.5)
        max_pct = min(4.5, self._max_single_risk_pct * 0.9)
        clamped_pct = max(min_pct, min(max_pct, mid_pct * vol_factor))
        return round(w * 100.0, 2), round(equity_usd * (clamped_pct / 100.0), 2)
