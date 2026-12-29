<h1 align="center">Agentic Trading Desk</h1>

<p align="center">
  <strong>A 24/7 Multi-Market (14 Cryptos + 20+ US Stocks/ETFs + Kalshi / Polymarket) Quant-First &amp; AI-Veto Trading Desk with skfolio HRP Sizing, SEC EDGAR &amp; Macro Intel, and Native Bracket Stop-Loss</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Language-English-0ea5e9?style=for-the-badge" alt="English" />
  <a href="./README.zh-TW.md">
    <img src="https://img.shields.io/badge/語言-切換至繁體中文-1e293b?style=for-the-badge" alt="切換至繁體中文" />
  </a>
</p>

---

## What Is This Project?

Most automated trading bots are opaque black boxes that dump raw terminal logs—making it hard for beginners to understand *why* a trade happened, while risking unguarded LLM hallucinations or negative-expectancy indicator chasing.

**Agentic Trading Desk** is a **transparent, beginner-friendly, 24/7 multi-market quantitative + agentic trading system** built with deterministic production guardrails from day one:

1. **Unified Multi-Market Architecture**: Trades **14 Crypto Spot pairs** (batch-polled via Binance.US public feed, executed on Paper / Alpaca / CCXT), **20+ US Stocks, Leveraged & Inverse ETFs** (20 core tickers including `SPY, QQQ, NVDA, TSLA, COIN, MSTR, TQQQ, SOXL, SOXS, BITI, SH, SQQQ` + up to 8 dynamic `finvizfinance` high-relative-volume momentum picks via Alpaca IEX & `yfinance`), and **Prediction Markets** (`PREDICTION_PROVIDER=kalshi|polymarket`: US CFTC-regulated Kalshi Demo/Live V2 or Polymarket read-only) under one ledger, equity curve, and risk engine.
2. **Quant-First Signal Engine + Single-Call AI Black-Swan Veto Officer**: Entry, Stop-Loss, and Take-Profit are generated **100% by walk-forward backtest-proven Python formulas** (`4H_BB_REVERSION` for Crypto, `1D_RSI2_CONNORS` + `1H_TREND_PULLBACK` for US Stocks/ETFs, and `$0` CRR Binomial Tree / Black-Scholes pricing for crypto binary markets). LLMs never invent random entries or override mathematical SL/TP—only when a quant setup triggers does a single-call **AI Veto Officer** inspect **Google News RSS, SEC EDGAR Form 4/8-K (`edgartools`), and US Macro VIX/10Y (`fredapi`/`yfinance`)** to `APPROVE`, `REDUCE_HALF`, or `VETO` black-swan landmines (cutting LLM calls by ~75%).
3. **High-Turnover Small-Bet Diversification (`skfolio` HRP) & Native Bracket Safety**: Position sizes are volatility- and correlation-scaled by **`skfolio` Hierarchical Risk Parity (HRP)** (`2.5%–4.5%` target per trade, `5%` single-trade cap, up to `15` concurrent open positions, `75%` combined total exposure cap). US stock/ETF entries attach native **Alpaca GTC Bracket orders**, runtime controls persist in SQLite across restarts, and `TRADING_MODE` stays locked server-side in `.env`.

---

## Key Features

- **Institutional Carbon Terminal UI (`IBM Plex` + `Noto Sans TC`)**
  - **Animated 8-Node Decision Pipeline (React Flow)**: Live scanning bars and flowing edges highlight each active node in real time; click any node to inspect plain-language reasoning, confidence, and cost.
  - **Runtime Market Toggles, One-Click Sync & Universal Testnet Reset**: Independently toggle **CEX / US Equities** and **Prediction Market** trading, click **Sync** to reconcile balances/positions immediately, or reset Testnet positions (including extended-hours stock limits & Kalshi Demo contracts) back to zero PnL for clean strategy testing.
  - **Position Seatbelt Cards (Framer Motion)**: Live Stop-Loss / Take-Profit rails supporting CEX spot, US Stocks/Inverse ETFs, and Kalshi / Polymarket binary contracts (`$0.01–$0.99`, YES/NO badges, expiry countdown).
  - **Multi-Market Watchlist, Activity Tape & Trade Ledger**: Live batch-polled quotes across 14 Crypto pairs, 20+ US Stocks/ETFs, and 6 active prediction events. Clicking **Analyze →** runs a `$0` pure-quant diagnostic when no setup is present rather than forcing negative-EV trades.
- **Backtest-Proven Quant-First Engine + Offline Research Lab**
  - **3 Walk-Forward Validated Strategies (`quant_strategies.py`)**: Validated across 84 historical backtests (70%/30% out-of-sample split with realistic commissions)—Crypto runs **`4H_BB_REVERSION`** (`68%–75%` win rate), while US Equities & Leveraged/Inverse ETFs run **`1D_RSI2_CONNORS`** (`65.6%–80.7%` 5-year win rate; inverse ETFs like `SOXS/SQQQ/BITI` automatically activate only in true bear regimes above `1D EMA200`) and **`1H_TREND_PULLBACK`** (`58.8%–76.9%` win rate on `NVDA/SOXL`).
  - **Pure-Python Binomial Tree + Black-Scholes Binary Pricer (`$0` LLM)**: Prices crypto threshold prediction markets via realized volatility and 100-step CRR binomial trees to compute exact fair probability and Edge.
  - **`skfolio` HRP Sizing + Fast-Turnover Trailing Stop**: Volatility-adjusted small bets (`2.5%–4.5%`, `MAX_OPEN_POSITIONS=15`), fast trailing stop (`+1.2%` breakeven lock, `+2.5%` activates `1.0%` trail), and native Alpaca GTC Bracket hard stops.
- **Dip-Priority Scanner + 7-Layer Free Multi-Asset Intelligence + Reflector Agent**
  - **Dip-Priority Oversold Scanner**: Skips held symbols and cooldown windows (60s scan cooldown + 30-min post-stop-loss cooldown), prioritizing deeper 24h pullbacks suited for mean-reversion and trend-pullback setups across Crypto and open US Equities.
  - **7-Layer `$0` Intelligence Context**: Feeds the AI Veto Officer with **(1)** `15m/1h/4h/1d` trends & `ATR(14)%`, **(2)** `4h` support/resistance, **(3)** Top-10 orderbook spread & bid/ask imbalance, **(4)** BTC macro regime, **(5)** Crypto Fear & Greed Index, **(6)** live Google News RSS, and **(7)** **SEC EDGAR Form 4 insider & 8-K/10-Q filings (`edgartools`)** + **US Macro VIX / 10Y Treasury Yield / Fed Funds Rate (`fredapi` / `yfinance`)**.
  - **Post-Trade Reflector Agent**: Runs asynchronously after every closed position (TP/SL or external exchange close), distilling one reusable lesson into SQLite `trade_lessons` for future Veto & PM reviews.
- **Cost-Optimized Multi-Model Free LLM Pool**
  - Quiet markets and non-triggered quant scans consume **zero LLM tokens (`$0.00`)**.
  - Primary pool rotates across **Groq Free Tier models (`openai/gpt-oss-20b` → `qwen/qwen3.8-27b` → `openai/gpt-oss-120b`, 300 free RPD total)** with automatic HTTP 429 `retry-after` cooldowns, falling back seamlessly to **Google Gemini (`gemini-3.5-flash-lite`)**.
- **Continuous Two-Way Exchange Sync & Deterministic Risk Guardrails**
  - Background `ExchangeReconciler` syncs Alpaca + Kalshi cash balances, external opens, and external closes every 20 seconds (while protecting resting Kalshi limit orders and deduplicating positions) and broadcasts live updates over WebSocket.
  - Pure-Python `RiskManager` enforces single-trade risk cap (`5%`), max open positions (`15`), combined dual-market exposure cap (`75%`), `min_notional`, Kalshi cash-proportion sizing, `$0.01–$0.99` binary bounds, daily drawdown breaker (`-5%`), 30-min post-SL cooldown, API failure breaker, and daily LLM budget cap.
- **Two-Way Telegram Remote Control**
  - Instant alerts for pending tickets, fills, auto-closes, reconciliation anomalies, and circuit breakers, plus remote commands: `/status`, `/stop`, `/resume`, `/help`.

---

## Empirical Backtest Benchmark & Offline Quant Lab

Before wiring strategies into live execution, we ran an **84-backtest walk-forward tournament** (`70%` in-sample / `30%` out-of-sample, deducting `0.10%` crypto and `0.03%` US stock commissions via `FractionalBacktest`):

| Strategy ID | Asset Class & Timeframe | Entry & Target Rule | Representative Win Rate & Profit Factor |
| :--- | :--- | :--- | :--- |
| **`4H_BB_REVERSION`** | Crypto (`BTC, ETH, SOL` · `4H`) | `Close > EMA200 × 0.96` + `4H` Bollinger `(20, 2σ)` lower-band pierce & reclaim → `4H SMA20` | `ETH` **75.0% WR** (PF `1.70`, Max DD `-2.26%`) · `BTC` **71.4% WR** (PF `1.42`) · `SOL` **68.0% WR** (PF `1.24`) |
| **`1D_RSI2_CONNORS`** | US Stocks, Leveraged & Inverse ETFs (`1D`, 5Y) | `Close > 1D EMA200` + `1D RSI(2) < 15` extreme pullback → `1D SMA(5)` | `NVDA` **80.7% WR** (PF `3.49`, Max DD `-3.46%`) · `QQQ` **70.0% WR** · `TQQQ` **68.5% WR** · `SPY` **65.6% WR** · `SOXS` **57.1% WR** (PF `2.26`) |
| **`1H_TREND_PULLBACK`** | High-Beta US Equities/ETFs (`1H`) | `1H EMA50 > EMA200` + 3-bar `RSI(14) ≤ 46` dip + reclaim `EMA20` → `2.2× ATR` TP | `SOXL` **76.9% WR** (PF `3.96`) · `NVDA` **58.8% WR** (`66.7%` OOS, PF `2.71`) |
| *`Baseline_EMACross` (Retired)* | *Legacy `1H EMA20/50` Crossover* | *Momentum breakout chasing* | *`15.8%–42.9%` WR (`0/10` assets profitable after fees — replaced)* |

Run the offline research & performance audit tools anytime from `backend/`:

```bash
cd backend
# 1. Run multi-strategy walk-forward tournament across real Crypto & US Stock OHLCV
uv run python scripts/strategy_tournament.py

# 2. Run single-symbol historical backtest
uv run python scripts/backtest_strategy.py --symbol BTC/USDT --timeframe 4h

# 3. Generate QuantStats Sharpe / Sortino / Max Drawdown HTML tearsheet from SQLite ledger
uv run python scripts/quant_report.py --db ./var/trading_desk.db --out ./var/reports/tearsheet.html
```

---

## Architecture & Dataflow

Inspired by four open-source patterns: **isolated market tool plugins** (`solana-agent-kit` V2), **Execution Ticket safety gates** (`PumpDesk`), **reflective SQLite memory** (`TradingAgents`), and **Superforecasting probability edge estimation** (`Polymarket Agents`), upgraded with a **Quant-First + AI-Veto** execution core.

### System Architecture
![System Architecture](./diagrams/architecture.png)

### Real-Time Dataflow
![Realtime Dataflow](./diagrams/dataflow.png)

---

## Project Structure

```text
small_auto_trade/
├── .github/workflows/ci.yml      # GitHub Actions CI (15 backend unit tests + frontend typecheck)
├── diagrams/                     # Architecture & dataflow diagrams (.mmd / .svg / .png / .excalidraw)
├── start.bat / start.ps1         # One-click Windows launcher (starts backend + frontend + browser)
├── docker-compose.yml            # 24/7 VPS container orchestration (restart: unless-stopped)
├── Caddyfile                     # Automatic Let's Encrypt HTTPS reverse proxy for /api/*, /ws & UI
├── roadmap.md                    # Detailed phased implementation roadmap
├── USER_GUIDE.md                 # Beginner-friendly step-by-step operations manual (Traditional Chinese)
├── backend/                      # Python 3.11+ / FastAPI / SQLite (WAL) / WebSocket
│   ├── adapters/
│   │   ├── models.py             # Unified Pydantic v2 domain & event contracts
│   │   ├── cex_plugin.py         # Binance.US batch tickers + 220-bar 1h/4h OHLCV + crypto intel
│   │   ├── alpaca_stock_plugin.py# Alpaca IEX + yfinance 1D/4H/1H US stock/ETF feeds & market clock
│   │   ├── edgar_plugin.py       # Free SEC EDGAR Form 4 insider & 8-K/10-Q filings (edgartools)
│   │   ├── macro_plugin.py       # US Macro VIX, 10Y Treasury Yield & Fed Funds Rate (fredapi/yfinance)
│   │   ├── finviz_screener.py    # 6h cached dynamic US momentum stock screener (finvizfinance)
│   │   ├── kalshi_plugin.py      # US CFTC-regulated Kalshi Demo/Live V2 orders (Ed25519 / RSA-PSS)
│   │   └── polymarket_plugin.py  # Polymarket Gamma/CLOB public odds + Google News RSS
│   ├── agents/
│   │   ├── quant_strategies.py   # Walk-forward validated 4H_BB_REVERSION, 1D_RSI2_CONNORS & 1H_TREND_PULLBACK
│   │   ├── trigger.py            # Free pure-Python prediction-market & auxiliary trigger filters
│   │   ├── binary_pricer.py      # $0 pure-Python CRR Binomial Tree + Black-Scholes binary option pricer
│   │   ├── llm_client.py         # Groq multi-model 429-rotation pool → Gemini fallback
│   │   ├── cex_pipeline.py       # Dip-priority scanner, Quant-First execution & 1-call AI Veto Officer
│   │   ├── pm_pipeline.py        # Prediction Market quant fast-path & Superforecasting LLM pipeline
│   │   ├── reflector.py          # Post-Trade Reflector Agent (SQLite trade_lessons)
│   │   └── orchestrator.py       # 15s scheduler, batch price loop & pipeline coordinator
│   ├── core/
│   │   ├── portfolio_optimizer.py# skfolio Hierarchical Risk Parity (HRP) small-bet position sizer
│   │   ├── risk_manager.py       # Pure-Python deterministic risk engine (5% single / 15 pos / 75% total)
│   │   ├── paper_broker.py       # Paper ledger, ticket approval, fast trailing stop & auto TP/SL
│   │   ├── alpaca_broker.py      # Alpaca Paper/Live broker with GTC Bracket SL/TP & universal Testnet reset
│   │   ├── live_broker.py        # CCXT Testnet/Live broker with native exchange hard stop-loss
│   │   ├── reconciler.py         # Startup + 20s continuous two-way sync, auto-dedupe & Kalshi resting lock
│   │   ├── auth.py               # HMAC-SHA256 dashboard authentication
│   │   ├── database.py           # Async SQLite (WAL) persistence, runtime_settings & reflective memory
│   │   ├── event_bus.py          # WebSocket fan-out event bus
│   │   └── notifier.py           # Telegram alerts & two-way remote commands
│   ├── tests/test_phase4_safety.py # 15 automated safety, bracket, reconciler & quant regression tests
│   ├── scripts/                  # strategy_tournament.py, backtest_strategy.py, quant_report.py,
│   │                             # backup_sqlite.py, soak_check.py
│   └── server.py                 # FastAPI REST + WebSocket server
└── frontend/                     # Next.js 15 / Tailwind / Zustand / React Flow / Framer Motion
    └── src/
        ├── store/useBotStore.ts  # Initial snapshot hydration + WS exponential backoff reconnect
        └── components/           # ModeBanner, EquityHeader, MarketTickerBar, PipelineFlow, TicketModal,
                                  # PositionCard, LiveFeed, TradeHistory, ClearHistoryModal, LoginGate
```

---

## Quick Start

### Prerequisites
- Python 3.11+ ([`uv`](https://docs.astral.sh/uv/) recommended)
- Node.js 20+ and `npm`

### 1. Configure Backend Environment
```bash
cd backend
cp .env.example .env
```
Configure `backend/.env` based on your desired mode:
- **LLM Keys**: Add your free `GROQ_API_KEY` (and optional `GEMINI_API_KEY` fallback).
- **Execution Broker (`BROKER_PROVIDER=paper | alpaca | ccxt`)**:
  - `paper` *(default)*: Zero-key local SQLite simulated ledger.
  - `alpaca`: Free US-compliant `$100,000` Alpaca Paper Trading real API orders (set `ALPACA_API_KEY` & `ALPACA_API_SECRET`) or Live.
  - `ccxt`: Binance/Kraken Testnet or Live.
- **Prediction Market (`PREDICTION_PROVIDER=polymarket | kalshi`)**: Use free read-only Polymarket odds, or connect **Kalshi Demo V2** (`KALSHI_API_KEY_ID` & `KALSHI_PRIVATE_KEY_PATH`) for play-money CFTC-regulated binary orders.
- **Optional `$0` Intelligence & Alerts**: Set `EDGAR_IDENTITY="YourName you@example.com"` for SEC Form 4/8-K filings, `FRED_API_KEY` for FRED macro series (auto-falls back to `yfinance` `^VIX`/`^TNX` if blank), `FINVIZ_SCREENER_ENABLED=true`, and `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID`.

### 2. Launch Locally
- **One-Click on Windows**: Double-click `start.bat` (or run `.\start.ps1` in PowerShell) after running `uv sync` and `npm install` once.
- **Manual Two-Terminal Launch**:
  ```bash
  # Terminal 1 — Backend (Port 8000)
  cd backend
  uv sync
  uv run uvicorn server:app --host 127.0.0.1 --port 8000 --reload

  # Terminal 2 — Frontend (Port 3000)
  cd frontend
  npm install
  npm run dev
  ```
Open **http://localhost:3000** in your browser. For a beginner-friendly walkthrough (Traditional Chinese), see [USER_GUIDE.md](./USER_GUIDE.md).

### 3. Run Automated Verification
```bash
cd backend && uv run python -m unittest discover -s tests -v
cd ../frontend && npm run typecheck
```

### 4. 24/7 VPS Deployment (Docker + Automatic HTTPS)
```bash
# Set DOMAIN, DASHBOARD_PASSWORD, and AUTH_SECRET before launching on a public VPS
DOMAIN=trade.yourdomain.com docker compose up -d --build
```
- `Caddyfile` automatically provisions Let's Encrypt HTTPS certificates and reverse-proxies `/api/*`, `/ws`, and the Next.js frontend.
- Schedule daily SQLite hot backups via cron: `python backend/scripts/backup_sqlite.py --db ./backend/var/trading_desk.db --out ./backend/var/backups`.

---

## Roadmap Status

See [roadmap.md](./roadmap.md) for the full phased plan:

- [x] **Phase 0**: Monorepo skeleton, unified Pydantic contracts, and `Broker` / `Reconciler` abstractions
- [x] **Phase 1**: Zero-API mock-driven animated multi-agent dashboard and ticket approval loop
- [x] **Phase 2**: Live Binance.US market feed, Groq/Gemini pipeline, pure-Python risk & circuit breakers, and two-way Telegram bot
- [x] **Phase 3**: Polymarket Gamma/CLOB plugin, Google News Superforecasting agent, binary contract UI, and unified dual-market exposure risk
- [x] **Phase 4 (Core, Infra & Two-Way US Testnet)**: `AlpacaBroker` + `KalshiPlugin` V2 (`Ed25519`/RSA) + `LiveBroker`, 20s continuous two-way `ExchangeReconciler`, Post-Trade Reflector, Groq multi-model 429 rotation, institutional carbon UI with dual-market toggles, HMAC login (`LoginGate`), Docker + Caddy HTTPS, and SQLite hot backup
- [x] **Phase 4.5 (Multi-Asset Expansion & Engineering Hardening)**: US Stocks & Inverse ETFs with native Alpaca GTC Bracket SL/TP, `$0` CRR Binomial Tree + Black-Scholes binary pricer, batch CEX ticker polling (`-87.5%` requests), modular pipeline split, SQLite `runtime_settings` persistence, universal Testnet reset, and GitHub Actions CI
- [x] **Phase 5 (Quant-First + AI-Veto & Portfolio Intelligence)**: 84-backtest walk-forward tournament (`4H_BB_REVERSION`, `1D_RSI2_CONNORS`, `1H_TREND_PULLBACK`), single-call AI Black-Swan Veto Officer, `edgartools` SEC Form 4/8-K + `fredapi` Macro + `finvizfinance` dynamic screener, `skfolio` HRP small-bet sizing (`14` cryptos, `20+` stocks/ETFs, `15` max positions, `5%` single risk cap), and `QuantStats` tearsheet lab *(operational 7d Testnet → micro-live rollout in progress)*

---

## Disclaimer

This software defaults to Paper Trading (`TRADING_MODE=paper`) and is provided for educational and research purposes only. It is not financial advice. Trading cryptocurrencies, equities/ETFs, and prediction markets involves substantial risk of loss; always verify compliance with local regulations before enabling live trading.
