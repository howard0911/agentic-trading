<h1 align="center">Agentic Trading Desk</h1>

<p align="center">
  <strong>24/7 多市場（14 加密幣 + 20+ 美股／槓桿與反向 ETF + Kalshi / Polymarket）量化主導（Quant-First）＋ AI 避雷否決官（AI-Veto）、skfolio 風險平價、SEC／總經情報與交易所原生硬停損系統</strong>
</p>

<p align="center">
  <a href="./README.md">
    <img src="https://img.shields.io/badge/Language-Switch%20to%20English-1e293b?style=for-the-badge" alt="Switch to English" />
  </a>
  <img src="https://img.shields.io/badge/語言-繁體中文-0ea5e9?style=for-the-badge" alt="繁體中文" />
</p>

---

## 我想做什麼？（專案目標）

大多數自動交易機器人對新手來說都像一個「黑盒子」——只會吐出冰冷的終端機 Log，看不懂為什麼買賣，更擔心讓 AI 憑感覺亂追高或產生幻覺亂下單。

**Agentic Trading Desk** 的目標，是打造一套**新手看得懂、經歷史回測驗證、同時具備 24/7 實盤安全底線**的多市場量化＋Agent 自動化交易系統：

1. **多市場美國合規同台運作**：支援 **14 檔高流動性加密貨幣**（Binance.US 批次公開行情）、**20+ 檔美股與槓桿／反向 ETF**（核心 20 檔含 `SPY, QQQ, NVDA, TSLA, COIN, MSTR, TQQQ, SOXL, SOXS, BITI, SH, SQQQ` ＋ 每 6 小時自動融合最多 8 檔 `finvizfinance` 放量強勢股，透過 Alpaca Paper/Live 真實 API 撮合），以及**預測市場**（一行切換 `PREDICTION_PROVIDER=kalshi|polymarket`），共享同一套帳本、淨值曲線與風控引擎。
2. **回測冠軍量化主導（Quant-First）＋ AI 一票否決避雷官（AI-Veto）**：徹底告別「讓 AI 自己猜買點」！進場、硬停損（SL）與目標價（TP）100% 由**經 84 組真實歷史數據與 70/30 樣本外盲測勝出的純 Python 量化公式**產生（加密 `4H 布林下軌回歸`、美股/ETF `1D Connors RSI-2 超跌反彈` + `1H 多頭回踩`、預測市場 `$0 二項樹+Black-Scholes`）。AI 絕不篡改數學停損停利——只有當量化買點觸發時，才喚醒單次 **AI 避雷官**掃描 **Google 新聞、SEC EDGAR 高管買賣與重大公告（`edgartools`）及 VIX／美債總經（`fredapi`/`yfinance`）**，決定放行（`APPROVE`）、減半倉位（`REDUCE_HALF`）或一票否決黑天鵝（`VETO`），節省約 75% LLM 額度。
3. **高周轉輕倉分散（`skfolio` HRP）＋ 原生硬停損 ＋ 重啟持久化**：透過 `skfolio` 層次風險平價（HRP）依波動率與相關性自動配置小額分散倉位（單筆目標 `2.5%–4.5%`、上限 `5%`、最多同時 `15` 倉、雙市場合併總曝險上限 `75%`）；美股／ETF 開倉自動掛上 **Alpaca 原生 GTC Bracket 硬停損單**；網頁開關狀態全面持久化至 SQLite。

---

## 核心特色

- **機構碳黑終端介面（`IBM Plex` + `Noto Sans TC` 統一繁中字體）**
  - **8 節點動態決策流水線（React Flow）**：執行中節點底部顯示即時掃描光條與流動連線動畫，點擊任一節點即可查看白話推理、信心度與花費。
  - **雙市場獨立開關、一鍵對帳與全域 Testnet 重置**：頂部控制列可隨時獨立開關 **CEX／美股** 與 **預測市場** 自動交易、點「同步」立即與交易所雙向對帳，或一鍵清空 Testnet 倉位（涵蓋加密幣、美股盤後限價單與 Kalshi Demo 合約）將損益歸零重測策略。
  - **持倉安全帶（Framer Motion）**：極細 4px 停損／停利進度軌與即時滑動游標，支援加密貨幣、美股／反向 ETF 與 Kalshi / Polymarket 二元合約（`$0.01–$0.99`、YES/NO 標籤、到期倒數）。
  - **多市場緊湊報價表與交易日誌**：同步監控 14 個主流加密幣種、20+ 檔美股／ETF 與 6 個活躍預測市場。點擊任一列「**分析 →**」時，若未達量化買點會執行 `$0` 純量化體檢診斷，嚴守紀律絕不強行開單。
- **回測驗證量化專武 ＋ 離線量化研究實驗室**
  - **3 套盲測勝出量化信號（`quant_strategies.py`）**：加密貨幣採用 **`4H_BB_REVERSION`**（回測勝率 `68%–75%`）；美股／槓桿與反向 ETF 採用 **`1D_RSI2_CONNORS`**（5 年日線勝率 `65.6%–80.7%`，空頭崩盤期 `SOXS/SQQQ/BITI` 站上年線時自動觸發反向做空獲利）與 **`1H_TREND_PULLBACK`**（`NVDA/SOXL` 勝率 `58.8%–76.9%`）。
  - **純 Python 二項樹 + Black-Scholes 數學定價（`$0` LLM）**：遇到加密貨幣價格門檻類預測市場時，自動以實現波動率與 100 步 CRR 二項樹精準算出公允勝率與 Edge。
  - **`skfolio` HRP 風險平價 ＋ 快周轉移動停損**：單筆 `2.5%–4.5%` 輕倉分散（最多 15 倉），浮盈 `+1.2%` 自動鎖保本、達 `+2.5%` 啟動 `1.0%` 移動停損鎖利，搭配美股 Alpaca GTC Bracket 原生硬停損。
- **超跌優先掃描 + 7 大免費跨市場情報 + 盤後覆盤官（Reflector）**
  - **超跌／回踩優先掃描（Dip-Priority Scanner）**：自動跳過已持倉與冷卻中標的（60 秒掃描冷卻 + 停損後 30 分鐘冷卻），優先鎖定 24h 回檔最深、最接近布林下軌或 RSI-2 超跌買點的加密幣與開盤中之美股／ETF。
  - **7 大免費情報層（`$0`）**：為 AI 避雷官提供 **(1)** `15m/1h/4h/1d` 趨勢與 `ATR(14)%`、**(2)** `4h` 支撐壓力、**(3)** 前 10 檔盤口價差與買賣失衡、**(4)** BTC 大盤狀態、**(5)** 恐懼貪婪指數、**(6)** 即時 Google News RSS，以及 **(7)** **SEC EDGAR Form 4 內部人買賣與 8-K/10-Q 重大財報公告（`edgartools`）**＋**美國總經 VIX 恐慌指數／10Y 美債殖利率／聯準會利率（`fredapi` / `yfinance`）**。
  - **盤後覆盤官（Reflector Agent）**：每當持倉停利／停損或外部平倉時，背景提煉 1 條可執行教訓存入 SQLite `trade_lessons`，供後續 AI 避雷官與預測市場分析參考。
- **Groq 多模型免費輪替池 + 429 自動冷卻**
  - 未觸發量化買點時 **零 LLM 消耗（`$0.00`）**。
  - 觸發時自動輪替 **Groq Free Tier 3 顆模型（`openai/gpt-oss-20b` → `qwen/qwen3.8-27b` → `openai/gpt-oss-120b`，合計每日 300 次免費額度）**，遇 HTTP 429 自動依 `retry-after` 冷卻秒切下一顆，全數冷卻時無縫降級至 **Google Gemini（`gemini-3.5-flash-lite`）**。
- **每 20 秒雙向即時對帳與純 Python 風控鐵律**
  - `ExchangeReconciler` 每 20 秒背景雙向同步 Alpaca + Kalshi 餘額、外部開倉與外部平倉（自動去重並保護 Kalshi 排隊限價單不被誤關），即時寫入成交紀錄並透過 WebSocket 推送前端。
  - 純 Python `RiskManager` 強制執行：單筆倉位上限（`5%`）、最多同時開倉數（`15` 倉）、雙市場合併總曝險上限（`75%`）、Kalshi 現金比例保護、`min_notional`、單日虧損熔斷（`-5%`）、停損後 30 分鐘冷卻、API 連續失敗熔斷與每日 LLM 預算上限熔斷。
- **Telegram 雙向遠端監控**
  - 待審工單、成交、自動平倉、對帳異常與熔斷即時推播至手機，並支援遠端指令：`/status`、`/stop`、`/resume`、`/help`。

---

## 回測擂台實證數據與離線量化實驗室

上線前，我們針對真實加密貨幣與美股歷史 K 線執行了 **84 組多策略盲測擂台**（`70%` 樣本內 / `30%` 樣本外 Walk-Forward 驗證，並扣除加密 `0.10%`、美股 `0.03%` 雙邊真實手續費）：

| 策略代號 | 適用市場與週期 | 核心進出場規則 | 代表性真實回測勝率與獲利因子（PF） |
| :--- | :--- | :--- | :--- |
| **`4H_BB_REVERSION`** | 加密貨幣（`BTC, ETH, SOL` · `4H`） | `Close > EMA200 × 0.96` 保護 ＋ 刺穿 `4H` 布林 `(20, 2σ)` 下軌收回 → `4H SMA20` 中軌停利 | `ETH` **勝率 75.0%**（PF `1.70`，最大回撤 `-2.26%`）· `BTC` **勝率 71.4%**（PF `1.42`）· `SOL` **勝率 68.0%**（PF `1.24`） |
| **`1D_RSI2_CONNORS`** | 美股、槓桿與反向 ETF（`1D`，5 年） | `Close > 1D EMA200` 長多濾網 ＋ `1D RSI(2) < 15` 極度超跌 → `1D SMA(5)` 均線回歸 | `NVDA` **勝率 80.7%**（PF `3.49`，最大回撤 `-3.46%`）· `QQQ` **70.0%** · `TQQQ` **68.5%** · `SPY` **65.6%** · 反向 `SOXS` **57.1%**（PF `2.26`） |
| **`1H_TREND_PULLBACK`** | 高波動美股／槓桿 ETF（`1H`） | `1H EMA50 > EMA200` 多頭排列 ＋ 近 3 根 `RSI(14) ≤ 46` 洗盤後重新站回 `EMA20` → `2.2× ATR` 停利 | `SOXL` **勝率 76.9%**（PF `3.96`）· `NVDA` **勝率 58.8%**（樣本外 `66.7%`，PF `2.71`） |
| *`Baseline_EMACross`（已淘汰）* | *舊版 `1H EMA20/50` 金叉追漲* | *短線突破追高* | *勝率僅 `15.8%–42.9%`（扣手續費後 `0/10` 標的獲利，已全面移除）* |

可隨時在 `backend/` 執行內建離線回測與帳戶績效體檢工具：

```bash
cd backend
# 1. 執行多策略真實歷史數據 + 70/30 樣本外盲測擂台
uv run python scripts/strategy_tournament.py

# 2. 執行單一標的歷史回測
uv run python scripts/backtest_strategy.py --symbol BTC/USDT --timeframe 4h

# 3. 從 SQLite 真實成交帳本產出 QuantStats 夏普值／最大回撤 HTML 專業體檢報告
uv run python scripts/quant_report.py --db ./var/trading_desk.db --out ./var/reports/tearsheet.html
```

---

## 系統架構與資料流

借鏡 4 個開源設計：**工具隔離（`solana-agent-kit` V2）**、**工單閘門與安全邊界（`PumpDesk`）**、**SQLite 反思記憶（`TradingAgents`）**、**預測市場獨立情報分析（`Polymarket Agents`）**，並升級為 **量化主導（Quant-First）＋ AI 避雷否決（AI-Veto）** 雙核架構。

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
├── start.bat / start.ps1         # Windows 一鍵啟動腳本（同時開啟後端 + 前端 + 瀏覽器）
├── docker-compose.yml            # 24/7 雲端 VPS 容器常駐編排 (restart: unless-stopped)
├── Caddyfile                     # Let's Encrypt 自動 HTTPS 反向代理 (/api/*, /ws 與前端)
├── roadmap.md                    # 完整分階段實作路線圖
├── USER_GUIDE.md                 # 免懂程式碼的小白使用說明書
├── backend/                      # Python 3.11+ / FastAPI / SQLite (WAL) / WebSocket
│   ├── adapters/
│   │   ├── models.py             # 統一 Pydantic v2 資料與事件模型
│   │   ├── cex_plugin.py         # Binance.US 批次報價 + 220 根 1h/4h K 線 + 加密情報
│   │   ├── alpaca_stock_plugin.py# Alpaca IEX + yfinance 1D/4H/1H 美股與 ETF 行情及開盤偵測
│   │   ├── edgar_plugin.py       # 免費 SEC EDGAR Form 4 內部人交易與 8-K/10-Q 公告 (edgartools)
│   │   ├── macro_plugin.py       # 美國總經 VIX、10Y 殖利率與聯準會利率 (fredapi / yfinance)
│   │   ├── finviz_screener.py    # 每 6 小時動態篩選美股放量強勢股 (finvizfinance)
│   │   ├── kalshi_plugin.py      # 美國 CFTC 合規 Kalshi Demo/Live V2 下單（Ed25519 / RSA-PSS）
│   │   └── polymarket_plugin.py  # Polymarket Gamma/CLOB 免費公開賠率 + Google News RSS
│   ├── agents/
│   │   ├── quant_strategies.py   # 回測勝出純 Python 量化引擎（4H布林回歸 / 1D RSI2 / 1H多頭回踩）
│   │   ├── trigger.py            # 預測市場與輔助異動濾網
│   │   ├── binary_pricer.py      # $0 純 Python CRR 二項樹 + Black-Scholes 二元定價器
│   │   ├── llm_client.py         # Groq 多模型 429 輪替池 → Gemini 備援
│   │   ├── cex_pipeline.py       # 超跌優先掃描、量化信號執行 + 單次呼叫 AI 避雷否決官（AI-Veto）
│   │   ├── pm_pipeline.py        # 預測市場量化定價快車道 + Superforecasting LLM 管線
│   │   ├── reflector.py          # 盤後覆盤官（Reflector Agent，寫入 SQLite trade_lessons）
│   │   └── orchestrator.py       # 15 秒輕量排程器、批次報價迴圈與狀態協調器
│   ├── core/
│   │   ├── portfolio_optimizer.py# skfolio HRP 層次風險平價輕倉配置器
│   │   ├── risk_manager.py       # 純 Python 確定性風控（單筆 5% / 15 倉上限 / 總曝險 75%）
│   │   ├── paper_broker.py       # 模擬盤帳本、工單審核、快周轉移動停損與自動平倉
│   │   ├── alpaca_broker.py      # Alpaca Paper/Live 引擎（美股 GTC Bracket 硬停損 + 全域 Testnet 重置）
│   │   ├── live_broker.py        # CCXT Testnet/Live 實盤引擎（含交易所原生硬停損）
│   │   ├── reconciler.py         # 開機 + 每 20 秒持續雙向對帳、防重複持倉去重與 Kalshi 掛單保護
│   │   ├── auth.py               # HMAC-SHA256 儀表板登入驗證
│   │   ├── database.py           # 非同步 SQLite (WAL) 持久化、runtime_settings 與復盤記憶
│   │   ├── event_bus.py          # WebSocket 事件廣播匯流排
│   │   └── notifier.py           # Telegram 告警推播與雙向遠端指令
│   ├── tests/test_phase4_safety.py # 15 項核心安全、Bracket 子單、對帳與量化回歸測試
│   ├── scripts/                  # strategy_tournament.py、backtest_strategy.py、quant_report.py、
│   │                             # backup_sqlite.py、soak_check.py
│   └── server.py                 # FastAPI REST + WebSocket 伺服器
└── frontend/                     # Next.js 15 / Tailwind / Zustand / React Flow / Framer Motion
    └── src/
        ├── store/useBotStore.ts  # 啟動快照恢復 + WS 指數退避重連
        └── components/           # ModeBanner, EquityHeader, MarketTickerBar, PipelineFlow, TicketModal,
                                  # PositionCard, LiveFeed, TradeHistory, ClearHistoryModal, LoginGate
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
依你的使用情境編輯 `backend/.env`：
- **免費 AI 金鑰**：填入免費 `GROQ_API_KEY`（選填 `GEMINI_API_KEY` 作為備援）。
- **下單引擎（`BROKER_PROVIDER=paper | alpaca | ccxt`）**：
  - `paper` *(預設)*：免 API Key 的本機 SQLite 模擬帳本。
  - `alpaca`：美國合規免費 `$100,000` 官方假錢真 API 下單（填入 `ALPACA_API_KEY` 與 `ALPACA_API_SECRET`）或實盤。
  - `ccxt`：Binance / Kraken Testnet 或實盤。
- **預測市場（`PREDICTION_PROVIDER=polymarket | kalshi`）**：預設免 Key 抓取 Polymarket 公開賠率；或填入 `KALSHI_API_KEY_ID` 與 `KALSHI_PRIVATE_KEY_PATH` 連接美國 CFTC 合規 **Kalshi Demo V2** 真實測試網下單。
- **選填 `$0` 情報增強與手機推播**：可設定 `EDGAR_IDENTITY="Name email@example.com"` 啟用 SEC 內部人公告、`FRED_API_KEY`（未填時自動以免費 `yfinance` `^VIX`/`^TNX` 替代）、`FINVIZ_SCREENER_ENABLED=true`，以及 `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID`。

### 3. 本機啟動
- **Windows 一鍵啟動（完成首次安裝後最推薦）**：雙擊專案根目錄的 `start.bat`（或在 PowerShell 執行 `.\start.ps1`）。
- **手動雙視窗啟動**：
  ```bash
  # 視窗 1 — 後端（Port 8000）
  cd backend
  uv sync
  uv run uvicorn server:app --host 127.0.0.1 --port 8000 --reload

  # 視窗 2 — 前端（Port 3000）
  cd frontend
  npm install
  npm run dev
  ```
打開瀏覽器前往 **http://localhost:3000** 即可開始使用。完整新手操作教學請參考 [小白使用說明書（USER_GUIDE.md）](./USER_GUIDE.md)。

### 4. 執行自動化測試驗證
```bash
cd backend && uv run python -m unittest discover -s tests -v
cd ../frontend && npm run typecheck
```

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
- [x] **Phase 2**：接入 Binance.US 真實行情、Groq/Gemini 管線、純 Python 熔斷器與 Telegram 雙向指令
- [x] **Phase 3**：外掛 Polymarket 預測市場（Gamma/CLOB 公開行情 + Google News Superforecasting 勝率分析 + 雙市場統一風控）
- [x] **Phase 4（核心、基礎設施與雙向合規測試網）**：`AlpacaBroker` + `KalshiPlugin` V2（Ed25519/RSA）+ `LiveBroker`、每 20 秒雙向持續對帳 `ExchangeReconciler`、盤後覆盤官、Groq 多模型 429 輪替、機構碳黑前端與雙市場獨立開關、儀表板登入、Docker + Caddy HTTPS 與 SQLite 熱備份
- [x] **Phase 4.5（多市場擴充與工程底座強化）**：接入美股與反向 ETF + Alpaca 原生 GTC Bracket 硬停損、`$0` 二項樹+Black-Scholes 數學定價器、Binance.US 批次報價（請求減 87.5%）、管線模組化拆分、SQLite `runtime_settings` 持久化、全域 Testnet 一鍵清倉歸零與 GitHub Actions CI
- [x] **Phase 5（回測擂台、Quant-First + AI-Veto 與投組風險平價）**：84 組歷史回測與樣本外盲測擂台（`4H_BB_REVERSION`、`1D_RSI2_CONNORS`、`1H_TREND_PULLBACK`）、單次呼叫 AI 黑天鵝避雷否決官、`edgartools` SEC + `fredapi` 總經 + `finvizfinance` 動態選股、`skfolio` HRP 輕倉分散（14 幣 + 20+ 美股/ETF、最多 15 倉、單筆上限 5%）與 `QuantStats` 績效體檢室（*營運階段：7 天 Testnet → 微額實盤推進中*）

---

## 免責聲明

本專案預設運行於模擬盤（`TRADING_MODE=paper`），僅供學習、量化研究與系統架構驗證使用，不構成任何投資建議。加密貨幣、美股／ETF 與預測市場交易均具有高風險，未來若啟用實盤模式，請務必自行評估風險承受度與所在地法規限制。
