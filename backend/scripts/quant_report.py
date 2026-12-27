"""Generate a QuantStats performance tearsheet & per-symbol attribution from SQLite."""

from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

import pandas as pd
import quantstats as qs


def load_equity_series(db_path: Path) -> pd.Series:
    """Load timestamped equity curve from SQLite as a sorted pandas Series."""
    with sqlite3.connect(db_path) as conn:
        df = pd.read_sql_query(
            "SELECT timestamp, equity FROM equity_points ORDER BY seq ASC",
            conn,
        )
    if df.empty:
        return pd.Series(dtype=float)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    df = df.dropna(subset=["timestamp", "equity"]).set_index("timestamp").sort_index()
    return df["equity"].astype(float)


def load_closed_trades(db_path: Path) -> pd.DataFrame:
    """Load all closed trade records from SQLite for win-rate and symbol attribution."""
    with sqlite3.connect(db_path) as conn:
        return pd.read_sql_query(
            """
            SELECT market, symbol, side, price, size_usd, pnl_usd, pnl_pct, reason, executed_at
            FROM trades
            WHERE action = 'CLOSE'
            ORDER BY seq ASC
            """,
            conn,
        )


def build_report(db_path: Path, html_out: Path) -> None:
    """Print terminal summary metrics and generate QuantStats HTML report when sufficient data exists."""
    if not db_path.exists():
        raise FileNotFoundError(f"SQLite database not found: {db_path}")

    equity = load_equity_series(db_path)
    trades = load_closed_trades(db_path)

    print("=" * 64)
    print(f"Agentic Trading Desk — QuantStats Performance Audit ({db_path.name})")
    print("=" * 64)
    print(f"Equity points recorded : {len(equity)}")
    if not equity.empty:
        start_eq = float(equity.iloc[0])
        end_eq = float(equity.iloc[-1])
        total_ret_pct = ((end_eq - start_eq) / start_eq * 100.0) if start_eq > 0 else 0.0
        running_peak = equity.cummax()
        dd_series = (equity - running_peak) / running_peak.replace(0, pd.NA)
        max_dd_pct = float(dd_series.min() * 100.0) if not dd_series.isna().all() else 0.0
        print(f"Start -> Current Equity: ${start_eq:,.2f} -> ${end_eq:,.2f} ({total_ret_pct:+.2f}%)")
        print(f"Intraday Max Drawdown  : {max_dd_pct:.2f}%")

    print(f"Closed trades recorded : {len(trades)}")
    if not trades.empty:
        pnl = trades["pnl_usd"].fillna(0.0).astype(float)
        wins = pnl[pnl > 0]
        losses = pnl[pnl < 0]
        win_rate = (len(wins) / len(pnl)) * 100.0 if len(pnl) > 0 else 0.0
        gross_profit = float(wins.sum())
        gross_loss = abs(float(losses.sum()))
        profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else float("inf")
        print(f"Win Rate               : {win_rate:.1f}% ({len(wins)}W / {len(losses)}L)")
        print(f"Total Realized PnL     : ${float(pnl.sum()):+.2f}")
        print(f"Profit Factor          : {profit_factor:.2f}")
        print("\nPer-Symbol Attribution:")
        by_sym = (
            trades.groupby("symbol", dropna=False)["pnl_usd"]
            .agg(["count", "sum", "mean"])
            .sort_values("sum", ascending=False)
        )
        for sym, row in by_sym.iterrows():
            print(f"  - {sym:<18} trades={int(row['count']):<3} net=${row['sum']:+8.2f}  avg=${row['mean']:+7.2f}")

    # Daily resampled returns for QuantStats statistical ratios + HTML tearsheet
    daily_equity = equity.resample("1D").last().dropna() if not equity.empty else pd.Series(dtype=float)
    daily_returns = daily_equity.pct_change().dropna()
    if len(daily_returns) >= 2 and float(daily_returns.std()) > 0:
        sharpe = float(qs.stats.sharpe(daily_returns))
        sortino = float(qs.stats.sortino(daily_returns))
        max_dd = float(qs.stats.max_drawdown(daily_returns)) * 100.0
        print("\nQuantStats Daily Return Metrics:")
        print(f"  Sharpe Ratio : {sharpe:.2f}")
        print(f"  Sortino Ratio: {sortino:.2f}")
        print(f"  Max Drawdown : {max_dd:.2f}%")
        html_out.parent.mkdir(parents=True, exist_ok=True)
        qs.reports.html(
            daily_returns.tz_localize(None),
            output=str(html_out),
            title="Agentic Trading Desk — QuantStats Report",
        )
        print(f"\nHTML Tearsheet saved to: {html_out}")
    else:
        print(
            "\nNote: Fewer than 2 distinct daily return observations with variance in current DB; "
            "run Testnet for >= 2 days to unlock full QuantStats Sharpe/HTML tearsheet."
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate QuantStats audit from trading_desk.db")
    parser.add_argument("--db", default="./var/trading_desk.db", help="Path to SQLite DB")
    parser.add_argument(
        "--out",
        default="./var/reports/quantstats_report.html",
        help="Path for HTML tearsheet output",
    )
    args = parser.parse_args()
    build_report(Path(args.db), Path(args.out))


if __name__ == "__main__":
    main()
