<h1 align="center">Agentic Trading Desk</h1>

<p align="center">
  <strong>24/7 多市場（14 加密幣 + 20+ 美股／槓桿與反向 ETF + Kalshi / Polymarket）量化主導（Quant-First）＋ AI 避雷否決官（AI-Veto）、skfolio 風險平價與交易所原生硬停損系統</strong>
</p>

<p align="center">
  <a href="./README.md">
    <img src="https://img.shields.io/badge/Language-Switch%20to%20English-1e293b?style=for-the-badge" alt="Switch to English" />
  </a>
  <img src="https://img.shields.io/badge/語言-繁體中文-0ea5e9?style=for-the-badge" alt="繁體中文" />
</p>

---

## 我想做什麼？（專案目標）

大多數自動交易機器人對新手來說都像一個「黑盒子」——只會吐出冰冷的終端機 Log，根本看不懂 Bot 為什麼買、為什麼沒買，也擔心 AI 產生幻覺亂下單。

**Agentic Trading Desk** 的目標，是打造一套**新手看得懂、同時具備 24/7 實盤安全底線**的雙市場自動化交易系統：

1. **多市場美國合規同台運作**：支援 **14 檔高流動性加密貨幣（Binance.US 批次公開行情）**、**20+ 檔美股與槓桿／反向 ETF（核心 `SPY, QQQ, NVDA, TSLA, COIN, MSTR, TQQQ, SOXL, SOXS, BITI, SH, SQQQ` + `finvizfinance` 動態強勢股，Alpaca Paper/Live 真實 API 撮合）**，以及**預測市場（一行切換 `PREDICTION_PROVIDER=kalshi|polymarket`）**，共享同一套帳本與風控。
2. **回測冠軍量化主導（Quant-First）＋ AI 一票否決避雷官（AI-Veto）**：徹底告別「讓 AI 憑感覺猜買點」！進場、硬停損與目標價 100% 由**經 84 組真實歷史數據與樣本外盲測勝出的純 Python 量化策略**產生（加密 `4H 布林下軌回歸`、美股/ETF `1D Connors RSI-2 超跌反彈` + `1H 多頭回踩`、預測市場 `$0 二項樹+Black-Scholes`）；只有當量化買點觸發時，才由單次 **AI 避雷官**掃描**新聞 RSS、SEC EDGAR 高管買賣/重大公告（`edgartools`）與 VIX/美債總經（`fredapi`）**決定放行、減半倉位或一票否決黑天鵝（節省 75% LLM 額度）。
3. **高頻輕倉分散（`skfolio` HRP）＋ 原生硬停損 ＋ 重啟持久化**：由 `skfolio` 層次風險平價自動為每檔標的計算波動率調整輕倉（單筆 `2.5%–4.5%`、上限 `5%`、最多同時 `15` 倉分散、總曝險上限 `75%`）；美股／ETF 開倉自動掛上 Alpaca 交易所原生 GTC Bracket 硬停損單；網頁開關狀態全面持久化至 SQLite。

---

## 核心特色

- **機構碳黑終端介面（`IBM Plex` + `Noto Sans TC` 統一繁中字體）**
  - **8 節點動態決策流水線（React Flow）**：執行中節點底部顯示即時掃描光條與流動連線動畫，點擊任一節點即可查看白話推理、信心度與花費。
  - **雙市場獨立開關與一鍵同步**：頂部指令列可隨時獨立開關 **CEX** 與 **預測市場** 自動交易，並可點「同步」立即與交易所對帳。
  - **持倉安全帶（Framer Motion）**：極細 4px 停損／停利進度軌與即時滑動游標，支援 CEX 幣價與 Kalshi / Polymarket 二元合約（`$0.01–$0.99`、YES/NO 標籤、到期倒數）。
  - **多市場緊湊報價表與交易日誌**：透過批次 API 同步監控 14 個主流加密幣種、20+ 檔美股／槓桿與反向 ETF（每 6 小時自動融合 `finvizfinance` 放量強勢股）與 6 個活躍預測市場，每列支援一鍵「分析 →」。
- **回測驗證量化專武 ＋ 離線量化研究套件**
  - **3 套盲測勝出量化信號（`quant_strategies.py`）**：加密貨幣採用 **`4H_BB_REVERSION`**（回測勝率 `68%–75%`）；美股／ETF 採用 **`1D_RSI2_CONNORS`**（5 年日線勝率 `65.6%–80.7%`，空頭期自動於 `SOXS/SQQQ/BITI` 觸發反向獲利）與 **`1H_TREND_PULLBACK`**（`NVDA/SOXL` 勝率 `58.8%–76.9%`）。
  - **純 Python 二項樹 + Black-Scholes 數學定價（`$0` LLM）**：遇到加密貨幣價格門檻類預測市場時，以 100 步 CRR 二項樹與 Black-Scholes 精準計算公允勝率與 Edge。
  - **`skfolio` HRP 風險平價 ＋ 快進快出移動停損**：單筆 `2.5%–4.5%` 輕倉分散（最多 15 倉），浮盈 `+1.2%` 鎖保本、`+2.5%` 啟動 `1.0%` 移動停損，搭配美股 Alpaca GTC Bracket 原生硬停損與 Testnet 一鍵清倉歸零。
  - **內建回測擂台與績效體檢（`scripts/`）**：提供 `strategy_tournament.py`（`Backtesting.py` 多策略樣本外盲測擂台）、`backtest_strategy.py` 與 `quant_report.py`（`QuantStats` 夏普／回撤 HTML 體檢報告）。
- **CEX 5 大免費情報 + 擇優掃描 + 盤後覆盤官（Reflector）**
  - **擇優掃描（Top Mover）**：自動跳過已持倉與剛分析幣種，直接鎖定當下動能最活躍的幣進場分析。
  - **5 大免費加密情報（`$0`）**：結合 **15m/1h/4h 多時間框架**、**4h 支撐壓力與 ATR(14)%**、**前 10 檔盤口價差與買賣失衡**、**BTC 大盤連動**、**恐懼貪婪指數**與 **幣種即時新聞**。
  - **盤後覆盤官（Reflector Agent）**：每當持倉停利／停損或外部平倉時，背景提煉 1 條可執行教訓存入 SQLite `trade_lessons`，供下次決策主腦學習參考。
- **Groq 多模型免費輪替池 + 429 自動冷卻**
  - 免費 Python 異動濾網先過濾平盤，不浪費 API 額度。
  - 主力自動輪替 **Groq Free Tier 多顆模型（`openai/gpt-oss-20b` → `qwen/qwen3.8-27b` → `openai/gpt-oss-120b`，合計 300 次/天免費）**，撞 429 自動依 `retry-after` 冷卻並秒切下一顆，全數冷卻時無縫降級至 **Google Gemini（`gemini-3.5-flash-lite`）**。
- **每 20 秒雙向即時對帳與純 Python 風控**
  - `ExchangeReconciler` 每 20 秒背景雙向同步 Alpaca + Kalshi 餘額、外部開倉與外部平倉（並保護 Kalshi 排隊掛單不被誤關），自動寫入成交紀錄並透過 WebSocket 即時更新畫面。
  - 單筆倉位上限（10%）、雙市場合併總曝險上限（50%）、Kalshi 現金比例保護、`min_notional`、單日虧損熔斷（`-5%`）、API 連續失敗熔斷與每日 LLM 預算上限熔斷。
- **Telegram 雙向遠端監控**
  - 待審工單、成交、自動平倉與熔斷即時推播至手機，並支援遠端指令：`/status`、`/stop`、`/resume`、`/help`。

---

## 系統架構與資料流

借鏡 4 個開源設計：**工具隔離（`solana-agent-kit` V2）**、**工單閘門與安全邊界（`PumpDesk`）**、**固定管線 1 輪辯論 + SQLite 反思記憶（`TradingAgents`）**、**預測市場獨立情報分析（`Polymarket Agents`）**。

### 系統架構圖
![System Architecture](./diagrams/architecture.png)

### 即時資料流圖
![Realtime Dataflow](./diagrams/dataflow.png)

---

## 專案結構

```text
small_auto_trade/
├── .github/workflows/ci.yml      # GitHub Actions CI（後端 15 項回歸測試 + 前端型別檢查）
├── diagrams/                     # 架構圖與資料流圖 (.mmd / .svg / .png / .excalidraw)
├── roadmap.md                    # 完整分階段實作路線圖
├── backend/                      # Python 3.11+ / FastAPI / SQLite / WebSocket
│   ├── adapters/
│   │   ├── models.py             # 統一 Pydantic 資料模型
│   │   ├── cex_plugin.py         # Binance.US 批次報價 + 220 根 1h/4h K 線 + 5 大免費情報
│   │   ├── alpaca_stock_plugin.py# Alpaca IEX + yfinance 1D/4H/1H 美股與 ETF 行情及開盤偵測
│   │   ├── edgar_plugin.py       # 免費 SEC EDGAR Form 4 內部人交易與 8-K/10-Q 公告 (edgartools)
│   │   ├── macro_plugin.py       # 美國總經 VIX、10Y 殖利率與基準利率 (fredapi / yfinance)
│   │   ├── finviz_screener.py    # 每 6 小時動態篩選美股放量強勢股 (finvizfinance)
│   │   ├── kalshi_plugin.py      # 美國 CFTC 合規 Kalshi Demo/Live V2 下單（Ed25519 / RSA-PSS）
│   │   └── polymarket_plugin.py  # Polymarket Gamma/CLOB 免費公開賠率 + Google News RSS
│   ├── agents/
│   │   ├── quant_strategies.py   # 回測勝出純 Python 量化引擎（4H布林回歸 / 1D RSI2 / 1H多頭回踩）
│   │   ├── trigger.py            # 預測市場與輔助異動濾網
│   │   ├── binary_pricer.py      # $0 純 Python CRR 二項樹 + Black-Scholes 二元定價器
│   │   ├── llm_client.py         # Groq 多模型 429 輪替池 → Gemini 備援
│   │   ├── cex_pipeline.py       # 量化信號執行 + 單次呼叫 AI 黑天鵝避雷否決官（AI-Veto）
│   │   ├── pm_pipeline.py        # 預測市場量化定價快車道 + Superforecasting LLM 管線
│   │   ├── reflector.py          # 盤後覆盤官（Reflector Agent，寫入 SQLite trade_lessons）
│   │   └── orchestrator.py       # 15 秒輕量排程器、批次報價迴圈與狀態協調器
│   ├── core/
│   │   ├── portfolio_optimizer.py# skfolio HRP 層次風險平價輕倉配置器
│   │   ├── risk_manager.py       # 純 Python 確定性風控、15 倉上限與熔斷器
│   │   ├── paper_broker.py       # 模擬盤帳本、工單審核、快周轉移動停損與自動平倉
│   │   ├── alpaca_broker.py      # Alpaca Paper/Live 引擎（含美股 GTC Bracket 硬停損與全域 Testnet 重置）
│   │   ├── live_broker.py        # CCXT Testnet/Live 實盤引擎（含交易所原生硬停損）
│   │   ├── reconciler.py         # 開機 + 每 20 秒持續雙向對帳、防重複持倉去重與 Kalshi 掛單保護
│   │   ├── auth.py               # HMAC-SHA256 儀表板登入驗證
│   │   ├── database.py           # 非同步 SQLite (WAL) 持久化、runtime_settings 與復盤記憶
│   │   ├── event_bus.py          # WebSocket 事件廣播匯流排
│   │   └── notifier.py           # Telegram 告警推播與雙向遠端指令
│   ├── tests/test_phase4_safety.py # 15 項核心安全與量化回歸測試
│   ├── scripts/                  # strategy_tournament.py、backtest_strategy.py、quant_report.py、soak_check.py
│   └── server.py                 # FastAPI REST + WebSocket 伺服器
└── frontend/                     # Next.js 15 / Tailwind / Zustand / React Flow / Framer Motion
    └── src/
        ├── store/useBotStore.ts  # 啟動快照恢復 + WS 指數退避重連
        └── components/           # ModeBanner, EquityHeader, MarketTickerBar, PipelineFlow,
                                  # TicketModal, PositionCard, LiveFeed, TradeHistory
```

---

## 快速開始（Quick Start）

### 1. 環境需求
- Python 3.11+（建議使用 [`uv`](https://docs.astral.sh/uv/)）
- Node.js 20+ 與 `npm`

### 2. 設定後端環境變數
```bash
cd backend
cp .env.example .env
```
在 `backend/.env` 中填入你的免費 `GROQ_API_KEY`（選填 `GEMINI_API_KEY` 作為備援、`TELEGRAM_BOT_TOKEN` 與 `TELEGRAM_CHAT_ID` 啟用手機推播）。
> 透過 `BROKER_PROVIDER=paper | alpaca | ccxt` 一行切換下單引擎：`paper`（本機模擬帳本）、`alpaca`（美國合規免費 `$100,000` 官方假錢真 API 下單或實盤）、`ccxt`（Binance/Kraken Testnet 或實盤）。

### 3. 啟動後端（Port 8000）
```bash
cd backend
uv sync
uv run uvicorn server:app --host 127.0.0.1 --port 8000 --reload
```

### 4. 啟動前端（Port 3000）
```bash
cd frontend
npm install
npm run dev
```
打開瀏覽器前往 **http://localhost:3000** 即可開始使用。完整新手操作教學請參考 [小白使用說明書（USER_GUIDE.md）](./USER_GUIDE.md)。

### 5. 24/7 雲端 VPS 部署（Docker + Caddy 自動 HTTPS）
```bash
# 上線至公網 VPS 前，請先在 backend/.env 設定 DASHBOARD_PASSWORD 與 AUTH_SECRET
DOMAIN=trade.yourdomain.com docker compose up -d --build
```
- `Caddyfile` 會自動申請 Let's Encrypt HTTPS 憑證並反向代理 `/api/*`、`/ws` 與前端頁面。
- 建議在 VPS crontab 加入每日熱備份：`python backend/scripts/backup_sqlite.py --db ./backend/var/trading_desk.db --out ./backend/var/backups`。

---

## 開發進度（Roadmap）

詳細規劃請見 [roadmap.md](./roadmap.md)：

- [x] **Phase 0**：專案骨架、統一資料模型與 Broker 抽象層
- [x] **Phase 1**：Mock 驅動的完整多 Agent 視覺化控制台與工單閉環
- [x] **Phase 2**：接入 Binance.US 真實行情、Groq/Gemini 多 Agent 管線、純 Python 熔斷器與 Telegram 雙向指令
- [x] **Phase 3**：外掛 Polymarket 預測市場（Gamma/CLOB 免費公開行情 + Google News Superforecasting 勝率分析 + 雙市場統一風控）
- [x] **Phase 4（核心、基礎設施與雙向合規測試網）**：`AlpacaBroker` + `KalshiPlugin` V2（Ed25519/RSA）+ `LiveBroker`、每 20 秒雙向持續對帳 `ExchangeReconciler`、CEX 5 大情報 + 擇優掃描 + 盤後覆盤官、Groq 多模型 429 輪替、機構碳黑前端與雙市場獨立開關、儀表板登入、Docker + Caddy HTTPS、SQLite 熱備份與安全自動化測試（*營運階段：7 天 Testnet → 微額實盤待執行*）

---

## 免責聲明

本專案目前預設運行於模擬盤（`TRADING_MODE=paper`），僅供學習、研究與系統架構驗證使用，不構成任何投資建議。加密貨幣與預測市場交易具有高風險，未來若啟用實盤模式，請務必自行評估風險與所在地法規限制。
