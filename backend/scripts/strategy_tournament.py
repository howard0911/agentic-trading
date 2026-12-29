"""4-Strategy Quantitative Tournament across real Crypto (Binance.US 180d 1h) & US Stocks/ETFs (1y 1h)."""

from __future__ import annotations

import argparse
import time
import warnings
from pathlib import Path

import ccxt
import numpy as np
import pandas as pd
import yfinance as yf
from backtesting import Strategy
from backtesting.lib import FractionalBacktest

warnings.filterwarnings("ignore", category=UserWarning)

CRYPTO_UNIVERSE: list[str] = ["BTC/USDT", "ETH/USDT", "SOL/USDT", "DOGE/USDT"]
STOCK_UNIVERSE: list[str] = ["SPY", "QQQ", "TQQQ", "NVDA", "COIN", "SOXL"]


def _ema(values: pd.Series, span: int) -> pd.Series:
    return pd.Series(values).ewm(span=span, adjust=False).mean()


def _sma(values: pd.Series, window: int) -> pd.Series:
    return pd.Series(values).rolling(window).mean()


def _std(values: pd.Series, window: int) -> pd.Series:
    return pd.Series(values).rolling(window).std()


def _rsi(values: pd.Series, period: int) -> pd.Series:
    s = pd.Series(values, dtype=float)
    delta = s.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return rsi.fillna(50.0)


def _atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int) -> pd.Series:
    h = pd.Series(high, dtype=float)
    l = pd.Series(low, dtype=float)
    c = pd.Series(close, dtype=float)
    prev_c = c.shift(1)
    tr = pd.concat([(h - l), (h - prev_c).abs(), (l - prev_c).abs()], axis=1).max(axis=1)
    return tr.rolling(period).mean()


class RSI2ConnorsStrategy(Strategy):
    """Strategy A: Connors RSI(2) short-term oversold dip-buying in macro uptrends."""

    def init(self) -> None:
        self.ema200 = self.I(_ema, self.data.Close, 200)
        self.sma5 = self.I(_sma, self.data.Close, 5)
        self.rsi2 = self.I(_rsi, self.data.Close, 2)
        self.atr = self.I(_atr, self.data.High, self.data.Low, self.data.Close, 14)

    def next(self) -> None:
        price = float(self.data.Close[-1])
        atr_val = float(self.atr[-1])
        ema200_val = float(self.ema200[-1])
        sma5_val = float(self.sma5[-1])
        rsi2_val = float(self.rsi2[-1])
        if np.isnan(atr_val) or np.isnan(ema200_val) or np.isnan(sma5_val) or atr_val <= 0:
            return

        if self.position:
            # Fast mean-reversion exit as soon as price snaps back to 5-bar mean or RSI(2) >= 70
            if price >= sma5_val or rsi2_val >= 70.0:
                self.position.close()
            return

        if price > ema200_val and rsi2_val < 15.0:
            sl_price = max(price * 0.85, price - 2.5 * atr_val)
            self.buy(size=0.25, sl=sl_price)


class BollingerReversionStrategy(Strategy):
    """Strategy B: Bollinger Band (20, 2.0) lower-band rejection + reversion to SMA20 midline."""

    def init(self) -> None:
        self.sma20 = self.I(_sma, self.data.Close, 20)
        self.std20 = self.I(_std, self.data.Close, 20)
        self.ema200 = self.I(_ema, self.data.Close, 200)
        self.rsi14 = self.I(_rsi, self.data.Close, 14)
        self.atr = self.I(_atr, self.data.High, self.data.Low, self.data.Close, 14)

    def next(self) -> None:
        if len(self.data.Close) < 205:
            return
        price = float(self.data.Close[-1])
        prev_close = float(self.data.Close[-2])
        prev_low = float(self.data.Low[-2])
        sma20_now = float(self.sma20[-1])
        std20_now = float(self.std20[-1])
        sma20_prev = float(self.sma20[-2])
        std20_prev = float(self.std20[-2])
        ema200_now = float(self.ema200[-1])
        atr_val = float(self.atr[-1])
        if np.isnan(std20_now) or np.isnan(std20_prev) or np.isnan(atr_val) or atr_val <= 0:
            return

        bb_lower_now = sma20_now - 2.0 * std20_now
        bb_lower_prev = sma20_prev - 2.0 * std20_prev

        if self.position:
            if price >= sma20_now:
                self.position.close()
            return

        # Non-crash filter + prior bar pierced lower BB with RSI < 40 + current bar closed back inside
        if (
            price > ema200_now * 0.96
            and prev_low <= bb_lower_prev
            and float(self.rsi14[-2]) < 40.0
            and price > bb_lower_now
            and price > prev_close
        ):
            sl_price = max(price * 0.88, price - 1.8 * atr_val)
            self.buy(size=0.25, sl=sl_price)


class TrendPullbackStrategy(Strategy):
    """Strategy C: Uptrend (EMA50 > EMA200) RSI dip-and-reclaim EMA20 with fast trailing stop."""

    def init(self) -> None:
        self.ema20 = self.I(_ema, self.data.Close, 20)
        self.ema50 = self.I(_ema, self.data.Close, 50)
        self.ema200 = self.I(_ema, self.data.Close, 200)
        self.rsi14 = self.I(_rsi, self.data.Close, 14)
        self.atr = self.I(_atr, self.data.High, self.data.Low, self.data.Close, 14)
        self._entry_price = 0.0
        self._active_sl = 0.0

    def next(self) -> None:
        if len(self.data.Close) < 205:
            return
        price = float(self.data.Close[-1])
        open_p = float(self.data.Open[-1])
        atr_val = float(self.atr[-1])
        if np.isnan(atr_val) or atr_val <= 0:
            return

        if self.position:
            pnl_pct = ((price - self._entry_price) / self._entry_price) * 100.0
            if pnl_pct >= 2.5:
                self._active_sl = max(self._active_sl, price * 0.99)
            elif pnl_pct >= 1.2:
                self._active_sl = max(self._active_sl, self._entry_price * 1.0015)
            if price <= self._active_sl:
                self.position.close()
            return

        recent_min_rsi = min(float(self.rsi14[-2]), float(self.rsi14[-3]), float(self.rsi14[-4]))
        if (
            float(self.ema50[-1]) > float(self.ema200[-1])
            and recent_min_rsi <= 46.0
            and price > float(self.ema20[-1])
            and price > open_p
        ):
            sl_dist = max(price * 0.015, atr_val * 1.6)
            sl_price = price - sl_dist
            tp_price = price + sl_dist * 1.8
            self._entry_price = price
            self._active_sl = sl_price
            self.buy(size=0.25, sl=sl_price, tp=tp_price)


class BaselineEMACrossStrategy(Strategy):
    """Strategy D (Baseline): EMA20 crossing above EMA50 + ATR stop + trailing stop."""

    def init(self) -> None:
        self.fast = self.I(_ema, self.data.Close, 20)
        self.slow = self.I(_ema, self.data.Close, 50)
        self.atr = self.I(_atr, self.data.High, self.data.Low, self.data.Close, 14)
        self._entry_price = 0.0
        self._active_sl = 0.0

    def next(self) -> None:
        if len(self.data.Close) < 60:
            return
        price = float(self.data.Close[-1])
        atr_val = float(self.atr[-1])
        if np.isnan(atr_val) or atr_val <= 0:
            return

        if self.position:
            pnl_pct = ((price - self._entry_price) / self._entry_price) * 100.0
            if pnl_pct >= 2.5:
                self._active_sl = max(self._active_sl, price * 0.99)
            elif pnl_pct >= 1.2:
                self._active_sl = max(self._active_sl, self._entry_price * 1.0015)
            if price <= self._active_sl:
                self.position.close()
            return

        if float(self.fast[-2]) <= float(self.slow[-2]) and float(self.fast[-1]) > float(self.slow[-1]):
            sl_dist = max(price * 0.018, atr_val * 1.8)
            sl_price = price - sl_dist
            tp_price = price + sl_dist * 1.9
            self._entry_price = price
            self._active_sl = sl_price
            self.buy(size=0.25, sl=sl_price, tp=tp_price)


STRATEGIES: dict[str, type[Strategy]] = {
    "RSI2_Connors": RSI2ConnorsStrategy,
    "BB_Reversion": BollingerReversionStrategy,
    "Trend_Pullback": TrendPullbackStrategy,
    "Baseline_EMACross": BaselineEMACrossStrategy,
}


def fetch_crypto_1h(symbol: str, days: int = 180) -> pd.DataFrame:
    """Paginate Binance.US 1h candles across the requested lookback window."""
    exchange = ccxt.binanceus({"enableRateLimit": True})
    now_ms = int(time.time() * 1000)
    since_ms = now_ms - days * 86400 * 1000
    all_rows: list[list[float]] = []
    cursor = since_ms
    for _ in range(8):
        batch = exchange.fetch_ohlcv(symbol, timeframe="1h", since=cursor, limit=1000)
        if not batch:
            break
        all_rows.extend(batch)
        last_ts = int(batch[-1][0])
        if last_ts <= cursor or last_ts >= now_ms - 3600 * 1000:
            break
        cursor = last_ts + 3600 * 1000

    df = pd.DataFrame(all_rows, columns=["Timestamp", "Open", "High", "Low", "Close", "Volume"])
    df["Timestamp"] = pd.to_datetime(df["Timestamp"], unit="ms", utc=True).dt.tz_localize(None)
    df = df.drop_duplicates(subset=["Timestamp"], keep="last").set_index("Timestamp").sort_index()
    return df.dropna()


def fetch_stock_1h(symbol: str, period: str = "1y") -> pd.DataFrame:
    """Fetch 1-year hourly US stock / ETF candles via Yahoo Finance."""
    hist = yf.Ticker(symbol).history(period=period, interval="1h", auto_adjust=True)
    if hist is None or hist.empty:
        raise RuntimeError(f"Empty yfinance 1h data for {symbol}")
    df = hist[["Open", "High", "Low", "Close", "Volume"]].copy()
    if df.index.tz is not None:
        df.index = df.index.tz_localize(None)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df.dropna()


def _safe_float(val: object, default: float = 0.0) -> float:
    try:
        f = float(val)  # type: ignore[arg-type]
        return default if np.isnan(f) or np.isinf(f) else f
    except Exception:
        return default


def evaluate_single(
    df: pd.DataFrame,
    strat_cls: type[Strategy],
    commission: float,
) -> dict[str, float]:
    """Run FractionalBacktest on a DataFrame and return normalized metrics."""
    bt = FractionalBacktest(
        df,
        strat_cls,
        cash=10_000,
        commission=commission,
        exclusive_orders=True,
        fractional_unit=1e-4,
    )
    stats = bt.run()
    return {
        "return_pct": round(_safe_float(stats.get("Return [%]")), 2),
        "bh_pct": round(_safe_float(stats.get("Buy & Hold Return [%]")), 2),
        "win_rate_pct": round(_safe_float(stats.get("Win Rate [%]")), 1),
        "profit_factor": round(_safe_float(stats.get("Profit Factor")), 2),
        "max_dd_pct": round(_safe_float(stats.get("Max. Drawdown [%]")), 2),
        "sharpe": round(_safe_float(stats.get("Sharpe Ratio")), 2),
        "trades": int(_safe_float(stats.get("# Trades"))),
    }


def run_tournament(csv_out: Path) -> None:
    datasets: list[tuple[str, str, pd.DataFrame, float]] = []
    print("Downloading real historical candles (1H + 4H Crypto + 5Y Daily Stocks/ETFs)...")
    for sym in CRYPTO_UNIVERSE:
        df_1h = fetch_crypto_1h(sym, days=180)
        print(f"  [Crypto 1H] {sym:<10} bars={len(df_1h)} ({df_1h.index[0]} -> {df_1h.index[-1]})")
        datasets.append(("CRYPTO_1H", sym, df_1h, 0.001))

        df_1y = fetch_crypto_1h(sym, days=365)
        df_4h = (
            df_1y.resample("4h")
            .agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"})
            .dropna()
        )
        print(f"  [Crypto 4H] {sym:<10} bars={len(df_4h)} ({df_4h.index[0]} -> {df_4h.index[-1]})")
        datasets.append(("CRYPTO_4H", sym, df_4h, 0.001))

    for sym in STOCK_UNIVERSE:
        df_s1h = fetch_stock_1h(sym, period="1y")
        print(f"  [Stock  1H] {sym:<10} bars={len(df_s1h)} ({df_s1h.index[0]} -> {df_s1h.index[-1]})")
        datasets.append(("STOCK_1H", sym, df_s1h, 0.0003))

    for sym in [*STOCK_UNIVERSE, "BITI", "SQQQ", "SOXS"]:
        df_1d = fetch_stock_1h(sym, period="5y") if False else None
        hist_1d = yf.Ticker(sym).history(period="5y", interval="1d", auto_adjust=True)
        if hist_1d is not None and not hist_1d.empty:
            clean_1d = hist_1d[["Open", "High", "Low", "Close", "Volume"]].dropna()
            if clean_1d.index.tz is not None:
                clean_1d.index = clean_1d.index.tz_localize(None)
            print(f"  [Stock  1D] {sym:<10} bars={len(clean_1d)} ({clean_1d.index[0].date()} -> {clean_1d.index[-1].date()})")
            datasets.append(("STOCK_1D_5Y", sym, clean_1d, 0.0003))

    rows: list[dict[str, object]] = []
    for market_group, sym, df, comm in datasets:
        split_idx = max(250, int(len(df) * 0.70))
        # Include 205 warmup bars before the OOS split so EMA200 is warm from the start of OOS
        oos_start = max(0, split_idx - 205)
        df_oos = df.iloc[oos_start:].copy()

        for strat_name, strat_cls in STRATEGIES.items():
            full_m = evaluate_single(df, strat_cls, comm)
            oos_m = evaluate_single(df_oos, strat_cls, comm)
            passed = (
                full_m["trades"] >= 8
                and full_m["return_pct"] > 0.0
                and oos_m["return_pct"] >= 0.0
                and full_m["win_rate_pct"] >= 55.0
                and full_m["profit_factor"] >= 1.15
                and abs(full_m["max_dd_pct"]) < 20.0
            )
            rows.append(
                {
                    "group": market_group,
                    "symbol": sym,
                    "strategy": strat_name,
                    "return_pct": full_m["return_pct"],
                    "oos_return_pct": oos_m["return_pct"],
                    "bh_pct": full_m["bh_pct"],
                    "win_rate_pct": full_m["win_rate_pct"],
                    "oos_win_rate_pct": oos_m["win_rate_pct"],
                    "profit_factor": full_m["profit_factor"],
                    "max_dd_pct": full_m["max_dd_pct"],
                    "sharpe": full_m["sharpe"],
                    "trades": full_m["trades"],
                    "verdict": "PASS" if passed else "FAIL",
                }
            )

    res_df = pd.DataFrame(rows)
    csv_out.parent.mkdir(parents=True, exist_ok=True)
    res_df.to_csv(csv_out, index=False)

    print("\n" + "=" * 108)
    print("STRATEGY SUMMARY BY MARKET GROUP (AVERAGES ACROSS ASSETS)")
    print("=" * 108)
    grouped = (
        res_df.groupby(["group", "strategy"], as_index=False)
        .agg(
            avg_ret=("return_pct", "mean"),
            avg_oos_ret=("oos_return_pct", "mean"),
            avg_win_rate=("win_rate_pct", "mean"),
            avg_pf=("profit_factor", "mean"),
            worst_dd=("max_dd_pct", "min"),
            total_trades=("trades", "sum"),
            pass_count=("verdict", lambda s: int((s == "PASS").sum())),
        )
        .sort_values(["group", "avg_ret"], ascending=[True, False])
    )
    print(grouped.to_string(index=False))

    print("\n" + "=" * 108)
    print("FULL 40-BACKTEST LEADERBOARD (SORTED BY GROUP & FULL-PERIOD RETURN %)")
    print("=" * 108)
    sorted_all = res_df.sort_values(["group", "symbol", "return_pct"], ascending=[True, True, False])
    print(sorted_all.to_string(index=False))
    print(f"\nSaved full CSV results to: {csv_out}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run 4-strategy quantitative tournament")
    parser.add_argument("--out", default="./var/reports/tournament_results.csv")
    args = parser.parse_args()
    run_tournament(Path(args.out))


if __name__ == "__main__":
    main()
