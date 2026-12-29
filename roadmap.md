# 24/7 全天候 Multi-Agent 多市場量化＋AI 避雷自動交易系統 Roadmap

本專案最終目標：打造一套能**串接真實合規交易市場、24/7 全天候無人值守自動交易**（14 檔主流加密貨幣 + 20+ 檔美股／槓桿與反向 ETF + Kalshi / Polymarket 預測市場），以**回測驗證純 Python 量化策略主導買賣點（Quant-First）、單次呼叫 AI 避雷否決官過濾黑天鵝（AI-Veto）、`skfolio` HRP 風險平價輕倉分散**，並具備**新手看得懂的即時動畫監控與遠端緊急煞車**的生產級交易系統。

---

## 一、核心架構演進與 24/7 安全底線

### 1. 借鏡開源專案與實證量化升級的核心設計
1. **工具與市場隔離（`sendaifun/solana-agent-kit` V2）**：加密貨幣（`ccxt`）、美股／ETF（Alpaca IEX + `yfinance`）與預測市場（Kalshi V2 / Polymarket Gamma & CLOB）拆成獨立 Adapter Plugin，避免參數串擾與幻覺。
2. **安全邊界與可選工單閘門（`swcstudiospace/PumpDesk`）**：支援「工單人工核准（Ticket Mode）」與「全自動（Auto Mode）」；實盤開關鎖死在後端 `.env`（`TRADING_MODE=paper|testnet|live`），網頁絕不提供一鍵切實盤，只保留遠端 **Kill Switch**，且執行期開關持久化至 SQLite `runtime_settings`。
3. **量化主導（Quant-First）＋ AI 避雷否決官（AI-Veto）＋ 反思記憶（進化自 `TradingAgents`）**：
   - 徹底解決「讓 LLM 憑感覺做多因子選股勝率低、易追高殺低」的痛點：所有進場價、硬停損（SL）與目標價（TP）100% 由**經 84 組真實歷史數據與樣本外盲測勝出的純 Python 量化公式**產生（`4H_BB_REVERSION`、`1D_RSI2_CONNORS`、`1H_TREND_PULLBACK`）。
   - 只有當量化買點觸發時，才喚醒單次 **AI 避雷否決官（`AiVetoDecision`）** 綜合審查 **新聞 RSS、SEC EDGAR Form 4 內部人與 8-K 公告（`edgartools`）、美國總經 VIX／10Y 殖利率（`fredapi`）與 SQLite `trade_lessons` 復盤教訓**，決定 `APPROVE`、`REDUCE_HALF` 或 `VETO`（LLM 無權覆寫數學停損停利，且節省約 75% API 額度）。
4. **預測市場雙軌定價（數學二項樹 + `Polymarket Agents` Superforecasting）**：加密貨幣價格門檻類事件直接走 `$0` 純 Python **100 步 CRR 二項樹＋Black-Scholes 公允機率定價快車道**；政經事件走 Google News RSS + Superforecasting 期望值差（Edge）估算。

### 2. 24/7 無人值守實盤的 6 條保命線
1. **純程式風控一票否決 + `skfolio` HRP 輕倉分散**：LLM 只輸出 Pydantic 結構化審核 JSON，永遠無權直接下單；由 `skfolio` 層次風險平價動態配置單筆 `2.5%–4.5%` 小額倉位，並由純 Python `RiskManager` 強制鎖死單筆上限（`5%`）、最多同時開倉數（`15` 倉）、雙市場合併總曝險上限（`75%`）、`min_notional`、停損後 30 分鐘冷卻、每日最大虧損（`-5%`）與 LLM 預算上限。
2. **雲端常駐（Docker + Caddy 自動 HTTPS + VPS）**：後端引擎可部署於 24/7 Linux VPS（Docker `restart: unless-stopped`），公開網頁強制啟用 **HTTPS + HMAC-SHA256 登入驗證**。
3. **開機＋每 20 秒雙向自動對帳（`ExchangeReconciler`）+ 冪等下單（`clientOrderId`）**：持續同步 Alpaca + Kalshi 真實餘額、外部開倉與外部平倉（含防重複持倉去重與 Kalshi 排隊掛單保護），避免重啟失憶或重複下單。
4. **交易所原生硬停損（Alpaca GTC Bracket / CCXT Stop）**：美股／ETF 成交同步掛出 Alpaca 原生 `order_class="bracket"` GTC 硬停損停利單（平倉前自動清理子單），搭配本地快周轉移動停損（`+1.2%` 鎖保本 / `+2.5%` 啟動 `1.0%` 追蹤）。
5. **多層自動熔斷（Circuit Breakers）**：單日虧損達 `-5%`、API 連續失敗、或每日 LLM 預算耗盡時自動停止開新倉，同時保留既有持倉保護監控。
6. **手機主動告警與遠端停機（Telegram Bot）**：待審工單、成交、停損、對帳異常與熔斷即時推播至手機，並支援 `/status`、`/stop`、`/resume`、`/help` 雙向遙控。

> 參考圖表：
> - 系統架構圖：[diagrams/architecture.png](./diagrams/architecture.png)（原始碼：[architecture.mmd](./diagrams/architecture.mmd)）
> - 即時資料流圖：[diagrams/dataflow.png](./diagrams/dataflow.png)（原始碼：[dataflow.mmd](./diagrams/dataflow.mmd)）

---

## 二、專案資料夾骨架（Monorepo 現況）

```text
small_auto_trade/
├── .github/workflows/ci.yml      # GitHub Actions CI（後端 15 項回歸測試 + 前端型別檢查）
├── diagrams/                     # 架構圖與資料流圖 (.mmd / .svg / .png / .excalidraw)
├── start.bat / start.ps1         # Windows 一鍵啟動腳本
├── docker-compose.yml            # 24/7 VPS 常駐容器部署設定
├── Caddyfile                     # 自動 HTTPS 反向代理設定
├── roadmap.md                    # 本文件
├── USER_GUIDE.md                 # 小白使用說明書
├── backend/                      # Python 3.11+ / FastAPI / SQLite (WAL) / WebSocket
│   ├── Dockerfile
│   ├── adapters/
│   │   ├── models.py             # 統一 Quote / Ticket / Order / Position / Event Pydantic 模型
│   │   ├── cex_plugin.py         # Binance.US 批次報價 + 220 根 1h/4h K 線 + 加密情報
│   │   ├── alpaca_stock_plugin.py# Alpaca IEX + yfinance 1D/4H/1H 美股與 ETF 行情及開盤偵測
│   │   ├── edgar_plugin.py       # SEC EDGAR Form 4 內部人與 8-K/10-Q 重大公告 (edgartools)
│   │   ├── macro_plugin.py       # 美國總經 VIX、10Y 美債殖利率與聯準會利率 (fredapi/yfinance)
│   │   ├── finviz_screener.py    # 每 6 小時動態篩選美股放量強勢股 (finvizfinance)
│   │   ├── kalshi_plugin.py      # 美國 CFTC 合規 Kalshi Demo/Live V2 下單 (Ed25519 / RSA-PSS)
│   │   └── polymarket_plugin.py  # Polymarket Gamma/CLOB 公開賠率 + Google News RSS
│   ├── agents/
│   │   ├── quant_strategies.py   # 回測勝出純 Python 量化引擎 (4H_BB_REVERSION / 1D_RSI2 / 1H_PULLBACK)
│   │   ├── trigger.py            # 預測市場與輔助純 Python 異動濾網
│   │   ├── binary_pricer.py      # $0 純 Python CRR 二項樹 + Black-Scholes 二元合約定價器
│   │   ├── llm_client.py         # Groq 3 模型 429 自動冷卻輪替池 → Gemini 備援
│   │   ├── cex_pipeline.py       # 超跌優先掃描、Quant-First 執行與單次呼叫 AI 避雷否決官
│   │   ├── pm_pipeline.py        # 預測市場數學定價快車道 + Superforecasting LLM 管線
│   │   ├── reflector.py          # 盤後覆盤官 (SQLite trade_lessons)
│   │   └── orchestrator.py       # 15 秒輕量排程器、批次報價迴圈與雙管線協調器
│   ├── core/
│   │   ├── portfolio_optimizer.py# skfolio HRP 層次風險平價輕倉配置器
│   │   ├── risk_manager.py       # 純 Python 風控鐵律（5% 單筆 / 15 倉 / 75% 總曝險）+ 熔斷器
│   │   ├── broker_base.py        # 統一 Broker 抽象介面（含 clientOrderId 冪等設計）
│   │   ├── paper_broker.py       # 模擬盤帳本、工單狀態機與快周轉移動停損 (+1.2% 保本 / +2.5% 追蹤)
│   │   ├── alpaca_broker.py      # Alpaca Paper/Live 引擎（美股 GTC Bracket 硬停損 + 全域 Testnet 重置）
│   │   ├── live_broker.py        # CCXT Testnet/Live 引擎（含交易所原生硬停損）
│   │   ├── reconciler.py         # 開機 + 每 20 秒持續雙向對帳、防重複持倉去重與 Kalshi 掛單保護
│   │   ├── auth.py               # HMAC-SHA256 儀表板登入驗證
│   │   ├── notifier.py           # Telegram Bot 即時推播 + 雙向遠端指令
│   │   ├── event_bus.py          # 統一 WebSocket 事件匯流排
│   │   └── database.py           # 非同步 SQLite (WAL) Schema (含 runtime_settings 與 trade_lessons)
│   ├── scripts/                  # strategy_tournament.py, backtest_strategy.py, quant_report.py,
│   │                             # backup_sqlite.py, soak_check.py
│   ├── tests/test_phase4_safety.py # 15 項核心安全、Bracket 子單、對帳與量化回歸測試
│   ├── mock_runner.py            # 零 API 假事件產生器
│   ├── server.py                 # FastAPI REST + WebSocket 伺服器
│   ├── pyproject.toml / uv.lock
│   └── .env.example              # 環境變數範本（.env 不進 Git）
└── frontend/                     # Next.js 15 + Tailwind + Zustand + React Flow + Framer Motion
    └── src/
        ├── store/useBotStore.ts  # Zustand（啟動拉 Snapshot + 指數退避自動重連 WS）
        ├── components/           # ModeBanner, EquityHeader, MarketTickerBar, PipelineFlow, TicketModal,
        │                         # PositionCard, LiveFeed, TradeHistory, ClearHistoryModal, LoginGate
        └── app/page.tsx          # 主儀表板頁面
```

---

## 三、分階段實作路線圖（Phased Roadmap）

### Phase 0：專案骨架、事件契約與 Broker 抽象層 ✅ 已完成
- [x] 初始化 Git 儲存庫與 `.gitignore`（強制排除 `.env`、`*.db`、`*.pem`、`node_modules`、`.venv`）。
- [x] 建立 `backend/`（FastAPI、Pydantic v2、aiosqlite）與 `frontend/`（Next.js + Tailwind + Zustand + React Flow + Framer Motion + Recharts）。
- [x] 定義統一領域模型、`OrderRequest`（必帶 `client_order_id`）、`Broker` 與 `Reconciler` 介面。

---

### Phase 1：會動的多 Agent 視覺化控制台（Mock 驅動閉環）✅ 已完成
- [x] 實作 `event_bus.py`、`database.py`、`server.py`（`GET /api/snapshot`、`WS /ws`、工單審核、Kill Switch）。
- [x] 實作 `mock_runner.py` 與前端 `useBotStore.ts`（`F5` 重整不掉狀態、WS 指數退避重連）。
- [x] 完成機構碳黑前端區塊：`ModeBanner`、`PipelineFlow`、`TicketModal`、`PositionCard`、`LiveFeed`、`EquityHeader`、`TradeHistory`。

---

### Phase 2：接入 CEX 真實行情 + LLM 結構化管線 + 熔斷器 + Telegram 告警 ✅ 已完成
- [x] 實作 `adapters/cex_plugin.py`（`ccxt.async_support` 預設 `binanceus` 非同步行情、K 線與 `min_notional`）。
- [x] 實作 Groq / Gemini Pydantic Structured Output 客戶端，記錄每次 Token 與美金成本至 SQLite `agent_runs`。
- [x] 實作 `core/risk_manager.py`、`core/paper_broker.py`（重啟恢復持倉）與 `core/notifier.py`（Telegram 推播 + `/status`、`/stop`、`/resume`、`/help`），以及 `scripts/soak_check.py` 長跑健檢腳本。

---

### Phase 3：外掛 Polymarket 預測市場 ✅ 已完成
- [x] 實作 `adapters/polymarket_plugin.py`（唯讀抓取 Gamma / CLOB 事件、YES/NO 賠率、價差、到期時間與 Google News RSS）。
- [x] 實作預測市場 Superforecasting 勝率與期望值差（Edge）分析管線，擴充 `PositionCard.tsx` 二元合約安全帶顯示，並納入同一套 `RiskManager` 總曝險控管。

---

### Phase 4：雙向合規測試網（Alpaca + Kalshi）、持續對帳與雲端部署基礎設施 ✅ 已完成
- [x] 實作 `core/alpaca_broker.py`（美國合規免費 `$100,000` Paper / Live 真實 API 下單）與 `core/live_broker.py`（CCXT Testnet/Live + `LIVE_TRADING_CONFIRM=YES` 雙重鎖），一行 `BROKER_PROVIDER=paper|alpaca|ccxt` 切換。
- [x] 實作 `adapters/kalshi_plugin.py`（美國 CFTC 合規 Kalshi Demo/Live V2，支援 Ed25519/RSA-PSS 簽章與排隊限價單保護），一行 `PREDICTION_PROVIDER=polymarket|kalshi` 切換。
- [x] 實作 `core/reconciler.py`（開機 + 每 20 秒背景雙向持續對帳 + `POST /api/reconcile` 手動同步）、盤後覆盤官（`reflector.py` + `trade_lessons`）、Groq 3 模型 429 自動冷卻輪替池、雙市場獨立開關、HMAC 登入（`auth.py` + `LoginGate.tsx`）、Docker + `Caddyfile` 自動 HTTPS 與 `backup_sqlite.py` 熱備份。

---

### Phase 4.5：美股／反向 ETF 擴充、數學二項樹定價與工程體檢強化 ✅ 已完成
- [x] 接入免費 Alpaca IEX 美股與反向 ETF，自動偵測帳戶做空權限並為美股／ETF 掛上 **Alpaca 原生 GTC Bracket 硬停損停利單**（平倉前自動取消開放子單，盤後時段自動降級保護）。
- [x] 新增 `$0` 純 Python **100 步 CRR 二項樹 + Black-Scholes 數學定價器**（`agents/binary_pricer.py`）直連加密價格門檻類預測市場。
- [x] 工程架構重構：`orchestrator.py` 拆分為 `cex_pipeline.py`、`pm_pipeline.py`、`reflector.py`；Binance.US 報價改為批次 `fetch_tickers`（請求量減 87.5%）；執行期開關寫入 SQLite `runtime_settings` 跨重啟持久化；全域 Testnet 一鍵清倉歸零（含盤後限價單與 Kalshi Demo）；建立 GitHub Actions CI（`.github/workflows/ci.yml`）。

---

### Phase 5：84 組歷史回測擂台、Quant-First + AI-Veto 雙核升級與投組風險平價 ✅ 已完成
- [x] **離線量化實驗室與 84 組盲測擂台**：建立 `scripts/strategy_tournament.py`、`scripts/backtest_strategy.py`（`FractionalBacktest` 70/30 Walk-Forward 樣本外盲測，扣除真實手續費）與 `scripts/quant_report.py`（`QuantStats` 夏普值／最大回撤 HTML 體檢單）。實證淘汰低勝率 `1h EMA Cross`，確立 3 套高勝率主戰策略（`agents/quant_strategies.py`）：
  - 加密貨幣主戰 **`4H_BB_REVERSION`**（`BTC/ETH/SOL` 4H 勝率 `68.0%–75.0%`，最大回撤 `< 2.5%`）。
  - 美股／槓桿與反向 ETF 主戰 **`1D_RSI2_CONNORS`**（5 年日線勝率 `65.6%–80.7%`，空頭期自動於 `SOXS/SQQQ/BITI` 獲利）。
  - 高波動美股波段副戰 **`1H_TREND_PULLBACK`**（`NVDA/SOXL` 1H 勝率 `58.8%–76.9%`）。
- [x] **Quant-First + 單次呼叫 AI 避雷否決官（`AiVetoDecision`）**：重構 `cex_pipeline.py` 為超跌優先掃描 + 純量化觸發買點與數學 SL/TP，僅在買點成立時呼叫 1 次 LLM 審查黑天鵝（`APPROVE / REDUCE_HALF / VETO`），未達買點時零 LLM 消耗。
- [x] **跨市場免費基本面／總經情報與動態選股**：接入 `edgartools`（SEC EDGAR Form 4 內部人交易與 8-K/10-Q 公告）、`fredapi` / `yfinance`（美國 VIX、10Y 殖利率、基準利率）與 `finvizfinance`（每 6 小時動態補入最多 8 檔高相對成交量強勢美股）。
- [x] **`skfolio` HRP 風險平價與高周轉輕倉分散**：擴充至 **14 檔加密貨幣 + 20+ 檔美股／槓桿與反向 ETF**，由 `HierarchicalRiskParity` 動態配置單筆 `2.5%–4.5%` 輕倉（單筆上限 `5%`、最多同時 `15` 倉、合併總曝險上限 `75%`、快周轉移動停損 `+1.2%` 保本 / `+2.5%` 啟動 `1.0%` 追蹤），15 項後端回歸測試與前端型別檢查全數通過。

---

### Phase 6：階梯式營運驗證與微額實盤上線（Gradual Rollout，進行中）
- [ ] **Step 1 — Testnet 實戰觀察與 QuantStats 體檢（跑滿 7 天）**：在 `Alpaca Paper + Kalshi Demo` 雙測試網下觀察 `Quant-First + AI-Veto` 實際成交勝率、移動停損鎖利與對帳穩定度，透過 `quant_report.py` 檢驗夏普值與回撤。
- [ ] **Step 2 — 24/7 雲端 VPS 常駐與微額實盤（Ticket Mode 3 天 → Auto Mode 14 天）**：部署至 Docker + Caddy HTTPS Linux VPS，使用嚴禁提現且綁定 IP 白名單的實盤 API Key，確認扣除真實滑價與手續費後穩定正期望值。
- [ ] **Step 3 — 選配進階強化（視營運數據決定）**：美股財報日自動避險濾網（財報前 24h 自動減倉／跳過）、均值回歸動態均線出場追蹤（盤中即時追蹤 `4H SMA20` / `1D SMA5` 動態停利）。

---

## 四、目前狀態與下一步

Phase 0 ～ Phase 5 所有核心程式碼、84 組歷史回測驗證量化專武（`Quant-First + AI-Veto`）、7 大免費情報層（含 SEC EDGAR 與 VIX/美債總經）、`skfolio` HRP 15 倉輕倉分散、Alpaca 原生 GTC Bracket 硬停損、每 20 秒雙向對帳、15 項自動化回歸測試與 GitHub Actions CI 均已完成並通過。下一步為持續運行 Testnet 累積實戰樣本，並以 `scripts/quant_report.py` 定期檢視實盤前績效表現。
