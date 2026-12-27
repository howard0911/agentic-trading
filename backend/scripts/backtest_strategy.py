"""Offline Backtesting.py lab using live Binance.US historical OHLCV to validate desk parameters."""

from __future__ import annotations

import argparse
from pathlib import Path

import ccxt
import pandas as pd
from backtesting import Strategy
from backtesting.lib import FractionalBacktest


def _ema(series: pd.Series, span: int) -> pd.Series:
    return pd.Series(series).ewm(span=span, adjust=False).mean()


def _atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int) -> pd.Series:
    h = pd.Series(high)
    l = pd.Series(low)
    c = pd.Series(close)
    prev_c = c.shift(1)
    tr = pd.concat([(h - l), (h - prev_c).abs(), (l - prev_c).abs()], axis=1).max(axis=1)
    return tr.rolling(period).mean()


class DeskTrendTrailingStrategy(Strategy):
    """Mirrors the desk's core rules: EMA20/EMA50 trend filter + ATR anti-wick SL + trailing stop."""

    ema_fast = 20
    ema_slow = 50
    atr_period = 14
    sl_atr_mult = 1.8
    tp_rr_mult = 2.0

    def init(self) -> None:
        self.fast = self.I(_ema, self.data.Close, self.ema_fast)
        self.slow = self.I(_ema, self.data.Close, self.ema_slow)
        self.atr = self.I(_atr, self.data.High, self.data.Low, self.data.Close, self.atr_period)
        self._entry_price = 0.0
        self._active_sl = 0.0

    def next(self) -> None:
        price = float(self.data.Close[-1])
        atr_val = float(self.atr[-1])
        if pd.isna(atr_val) or atr_val <= 0:
            return

        if self.position:
            pnl_pct = ((price - self._entry_price) / self._entry_price) * 100.0
            # Mirror PaperBroker trailing stop: +1.5% breakeven lock, +3.0% 1.5% trail
            if pnl_pct >= 3.0:
                self._active_sl = max(self._active_sl, price * 0.985)
            elif pnl_pct >= 1.5:
                self._active_sl = max(self._active_sl, self._entry_price * 1.002)
            if price <= self._active_sl:
                self.position.close()
            return

        # Enter long when fast EMA crosses above slow EMA (uptrend confirmation)
        if self.fast[-2] <= self.slow[-2] and self.fast[-1] > self.slow[-1]:
            sl_dist = max(price * 0.022, atr_val * self.sl_atr_mult)
            sl_price = price - sl_dist
            tp_price = price + sl_dist * self.tp_rr_mult
            self._entry_price = price
            self._active_sl = sl_price
            self.buy(size=0.20, sl=sl_price, tp=tp_price)


def fetch_ohlcv_df(exchange_id: str, symbol: str, timeframe: str, limit: int) -> pd.DataFrame:
    """Download public historical OHLCV candles from CCXT into Backtesting.py DataFrame format."""
    exchange_cls = getattr(ccxt, exchange_id)
    exchange = exchange_cls({"enableRateLimit": True})
    raw = exchange.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
    df = pd.DataFrame(raw, columns=["Timestamp", "Open", "High", "Low", "Close", "Volume"])
    df["Timestamp"] = pd.to_datetime(df["Timestamp"], unit="ms", utc=True).dt.tz_localize(None)
    return df.set_index("Timestamp")


def run_backtest(exchange_id: str, symbol: str, timeframe: str, limit: int, html_out: Path | None) -> None:
    df = fetch_ohlcv_df(exchange_id, symbol, timeframe, limit)
    bt = FractionalBacktest(
        df,
        DeskTrendTrailingStrategy,
        cash=10_000,
        commission=0.001,
        exclusive_orders=True,
        fractional_unit=1e-4,
    )
    stats = bt.run()

    print("=" * 64)
    print(f"Backtesting.py Lab — {exchange_id.upper()} {symbol} ({timeframe}, {len(df)} bars)")
    print("=" * 64)
    for key in [
        "Start",
        "End",
        "Return [%]",
        "Buy & Hold Return [%]",
        "Max. Drawdown [%]",
        "Sharpe Ratio",
        "# Trades",
        "Win Rate [%]",
        "Profit Factor",
    ]:
        if key in stats:
            print(f"{key:<24}: {stats[key]}")

    if html_out is not None:
        html_out.parent.mkdir(parents=True, exist_ok=True)
        bt.plot(filename=str(html_out), open_browser=False)
        print(f"\nInteractive chart saved to: {html_out}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Backtest desk trend + trailing-stop rules on real OHLCV")
    parser.add_argument("--exchange", default="binanceus")
    parser.add_argument("--symbol", default="BTC/USDT")
    parser.add_argument("--timeframe", default="1h")
    parser.add_argument("--limit", type=int, default=1000)
    parser.add_argument("--out", default="./var/reports/backtest_report.html")
    args = parser.parse_args()
    run_backtest(args.exchange, args.symbol, args.timeframe, args.limit, Path(args.out))


if __name__ == "__main__":
    main()
