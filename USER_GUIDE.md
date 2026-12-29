# 📘 Agentic Trading Desk 小白使用說明書

這份說明書讓你**完全不用懂程式碼**，就能安全地在本機啟動系統、看懂量化＋AI 決策畫面、產出專業績效體檢表、用手機 Telegram 遙控，並在未來一步步安全升級到 24/7 雲端實盤。

---

## 一、快速啟動（本機免費模擬盤／官方測試網，完全不動真錢）

系統預設鎖死在 **`PAPER` 模擬盤**（給你 **$1,000 虛擬本金**，抓的是真實市場行情，但完全不會動用真錢）；若你在 `backend/.env` 已切為 **`TESTNET`**（Alpaca Paper `$100,000` + Kalshi Demo），則會用官方免費假錢進行真實交易所 API 下單與對帳。

### 最簡單：一鍵啟動（推薦）
- **方法 A（滑鼠點兩下）**：直接在專案資料夾找到 **`start.bat`** 點兩下，會自動啟動後端 + 前端並打開瀏覽器 **http://localhost:3000**。
- **方法 B（單行指令）**：在專案根目錄 PowerShell 執行：
  ```powershell
  .\start.ps1
  ```
- **關閉系統**：在視窗裡按一次 **`Ctrl + C`**，就會自動把後端與前端一起乾淨關閉。

### 備用：手動分開啟動 2 個視窗
如果你想分別看後端與前端各自的終端機 Log，也可以開 2 個視窗手動啟動：

- **視窗 1（後端，Port 8000）**：
  ```powershell
  cd backend
  .venv\Scripts\uvicorn.exe server:app --host 127.0.0.1 --port 8000 --reload
  ```
- **視窗 2（前端，Port 3000）**：
  ```powershell
  cd frontend
  npm run dev
  ```
打開瀏覽器前往：**http://localhost:3000**

> 💡 **小提醒**：你的持倉、餘額、開關設定與成交紀錄都會自動儲存在本地 SQLite 資料庫（`backend/var/trading_desk.db`），重開電腦或重啟後端都不會遺失。

---

## 二、網頁畫面 5 大區塊怎麼看？

### 1. 最上方控制列（ModeBanner）
- **模式徽章**：顯示目前是 `PAPER`（模擬盤）、`TESTNET`（測試網）還是 `LIVE`（實盤）。網頁端**永遠不能一鍵切實盤**，避免誤觸。
- **工單模式 vs 自動模式**：
  - **工單模式（新手觀察推薦）**：量化買點觸發且 AI 避雷官放行後，會先開一張「待審工單」，等你親自點「**核准**」才下單。
  - **自動模式**：通過量化買點、AI 避雷官與純程式風控後，直接自動下單成交。
- **立即分析**：不等每 15 秒自動排程，馬上喚醒系統掃描一次最接近超跌買點的標的。
- **雙市場獨立開關（CEX / 預測市場）**：可隨時獨立開啟或關閉「加密貨幣＋美股／ETF」與「預測市場」自動交易，且**重啟後端會自動記住你的開關與模式設定**。
- **同步（一鍵對帳）**：手動立即將 Alpaca 與 Kalshi 的餘額、外部開倉與外部平倉雙向同步回儀表板（背景每 20 秒也會自動對帳）。
- **清除歷史紀錄（Testnet 一鍵清倉歸零）**：想重頭測試新策略時，勾選「**重置帳戶**」會自動取消所有測試網掛單、平倉加密貨幣／美股／盤後限價單與 Kalshi Demo 持倉，帳戶總淨值對齊測試網餘額並將損益歸零重新起算（實盤模式已鎖死禁止一鍵清倉）。
- **Kill Switch（紅色緊急煞車）**：按下去立刻暫停所有掃描與開新倉，重啟後端亦保持暫停狀態直到你手動恢復。

### 2. 資金與花費儀表板（EquityHeader）
- 顯示**總淨值**（數字閃綠光代表賺錢、閃紅光代表虧損）、**可用現金**、**今日 LLM 花費**（平常純量化掃描為 `$0.0000`；觸發買點時優先走 Groq 免費 3 模型輪替池亦維持 `$0.0000`）與淨值曲線圖。
- 今日 LLM 花費會在每日 UTC 00:00 自動歸零。

### 3. 多市場即時行情（MarketTickerBar）
- **上排（加密貨幣 + 美股／槓桿與反向 ETF）**：
  - **14 檔主流加密幣**（Binance.US 批次即時報價：`BTC, ETH, SOL, DOGE, AVAX, LINK, XRP, AAVE, LTC, BCH, UNI, SHIB, PEPE, DOT`）。
  - **20+ 檔美股／槓桿與反向 ETF**（核心 20 檔 `SPY, QQQ, NVDA, TSLA, COIN, MSTR, AAPL, MSFT, AMZN, META, AMD, PLTR, TQQQ, SOXL, SOXS, MARA, RIOT, BITI, SH, SQQQ` ＋ 每 6 小時由 `finvizfinance` 自動挑出最多 8 檔高成交量強勢股）。其中反向 ETF（`SOXS / SQQQ / BITI / SH`）在空頭崩盤站上年線時會自動啟動，讓純做多帳戶也能在熊市獲利。
- **下排（Kalshi / Polymarket 預測市場）**：熱門高流動性預測市場的真實 YES / NO 賠率、價差與到期倒數；遇到 `BTC / ETH / SOL` 價格門檻事件時，系統會自動啟用 `$0` 純 Python **二項樹＋Black-Scholes 數學定價器**算出公允勝率與 Edge。
- 👉 點任一列右側的「**分析 →**」：
  - 若該標的**未達回測勝出買點**，系統會免費（`$0` LLM）顯示精確的量化體檢讀數（例如目前 RSI-2 或距離 4H 布林下軌位置）並嚴守紀律觀望，**絕不硬開負期望值單**；
  - 若**正好觸發量化買點**，會立即喚醒 **AI 避雷否決官**檢查最新新聞、SEC 內部人申報與 VIX／美債總經！

### 4. 會發光的決策流水線（PipelineFlow）
- **黃燈**：量化引擎或 AI 避雷官正在檢查中。
- **綠燈**：通過該關卡（或純量化體檢完成觀望）。
- **紅燈**：被 AI 避雷官一票否決（如重大財報地雷／高管拋售／VIX 恐慌飆升），或被純程式風控攔截（例如單筆超過 `5%`、已滿 `15` 筆同時持倉、雙市場合併總曝險超過 `75%`、剛停損處於 30 分鐘冷卻期、或重複買同一標的）。
- 👉 **點擊流程圖上的任何一個節點**，下方會直接展開白話中文推理與量化指標摘要。

### 5. 待審工單 & 持倉安全帶（TicketModal + PositionCard）
- **待審工單**：清楚列出觸發的回測策略名稱（歷史勝率參考）、`skfolio` HRP 風險平價建議輕倉金額（約 `2.5%–4.5%`）、進場價、數學硬停損（SL）、目標價（TP），以及 AI 避雷官的多空風險審查結論。
- **持倉安全帶**：每筆開倉中的部位都有一條橫向進度條——**左邊紅線是停損、右邊綠線是停利**，圓點會隨真實行情左右滑動：
  - 浮盈達 **`+1.2%`** 自動把停損上移鎖住保本；達 **`+2.5%`** 啟動 **`1.0%` 移動停損**替你鎖住波段利潤。
  - 美股／ETF 開倉會同步掛上 **Alpaca 交易所原生 GTC Bracket 硬停損單**（就算本機電腦關機，交易所端停損依然有效）。
  - 平倉後會自動寫入「成交紀錄」，並喚醒背景**盤後覆盤官（Reflector）**提煉一條經驗教訓存入資料庫。

---

## 三、一鍵產出「帳戶績效體檢表」與「歷史回測擂台」

跑了幾天模擬盤或測試網後，想知道自己的真實勝率、夏普比率（Sharpe Ratio）與最大回撤嗎？在 PowerShell 打開 `backend` 資料夾即可執行：

```powershell
cd backend

# 1. 產出你的帳戶真實成交 HTML 專業體檢報告（產生後直接用瀏覽器打開 tearsheet.html 即可觀看圖表）
.venv\Scripts\python.exe scripts\quant_report.py --db .\var\trading_desk.db --out .\var\reports\tearsheet.html

# 2. 重新跑一次多策略 × 真實加密＋美股歷史數據盲測擂台排行榜
.venv\Scripts\python.exe scripts\strategy_tournament.py
```

---

## 四、用手機 Telegram 隨時監控與遠端停機

只要後端有開啟且 `backend/.env` 已填入 `TELEGRAM_BOT_TOKEN` 與 `TELEGRAM_CHAT_ID`，出門在外也能直接跟你的 Telegram Bot 對話：

| 指令 | 功能 |
| :--- | :--- |
| `/status` | 查詢目前運行狀態、總淨值、可用現金、今日 AI 花費與所有開倉持倉盈虧 |
| `/stop` | 遠端啟動 **Kill Switch** 緊急停機，立即停止掃描與開新倉 |
| `/resume` | 解除暫停，恢復運行 |
| `/help` | 顯示可用指令說明 |

每當有新待審工單、成交、自動平倉、對帳異常或熔斷時，Bot 也會主動推播告警到你的手機。

---

## 五、未來上雲端 24/7 與接真錢的「安全通關 3 步驟」

請務必**循序漸進，切勿一開始就直接投入真錢**：

### 第 1 關：模擬盤 & 美國合規雙測試網（Alpaca Paper + Kalshi Demo，現在就能跑）
- **本機模擬盤（免 Key）**：`BROKER_PROVIDER=paper`、`TRADING_MODE=paper`。
- **一行切換美國合規官方測試網（免費假錢、真實交易所 API 撮合與每 20 秒雙向對帳）**：
  1. 到 https://app.alpaca.markets 免費開 Paper Trading 帳戶取得 Paper API Key（官方送 `$100,000` 測試金，可同時下單加密幣與美股／ETF）。
  2. （選配）到 Kalshi Demo 申請測試網金鑰，即可連預測市場一起真單測試。
  3. 修改 `backend/.env` 後重開 `start.bat` 即可開始：
     ```env
     TRADING_MODE=testnet
     BROKER_PROVIDER=alpaca
     ALPACA_API_KEY=你的_Paper_API_Key
     ALPACA_API_SECRET=你的_Paper_Secret_Key
     PREDICTION_PROVIDER=kalshi
     KALSHI_ENV=demo
     ```

### 第 2 關：租雲端主機 24/7 掛機 + Testnet 測試網（跑滿 7 天）
1. 租一台平價 Linux VPS（例如每月約 \$5–\$6 的 Ubuntu 主機）並安裝 Docker。
2. 將專案 `git clone` 至主機，在 `backend/.env` 務必設定：
   ```env
   DASHBOARD_PASSWORD=你的強密碼
   AUTH_SECRET=任意32字元以上亂數
   TRADING_MODE=testnet
   ```
3. 一鍵啟動（Caddy 會自動申請免費 HTTPS 鎖頭憑證）：
   ```bash
   DOMAIN=你的網域.com docker compose up -d --build
   ```
4. 建議於 VPS `crontab` 加入每日 SQLite 熱備份：
   ```bash
   0 4 * * * cd /path/to/small_auto_trade/backend && python3 scripts/backup_sqlite.py --db ./var/trading_desk.db --out ./var/backups
   ```
5. 連續跑滿 **7 天**，並用 `quant_report.py` 檢查真實勝率、手續費磨損與最大回撤均符合預期。

### 第 3 關：微額實盤（先工單模式 3 天 → 再評估全自動）
1. 申請實盤專用 API Key 時：
   - ✅ 只勾選「交易權限（Trading）」
   - ❌ **絕對禁止勾選「提現／轉帳（Withdraw）」**
   - 🔒 綁定你的 VPS 固定 IP 白名單
2. 在 `backend/.env` 填入實盤 API Key，並同時打開兩道實盤安全鎖：
   ```env
   TRADING_MODE=live
   LIVE_TRADING_CONFIRM=YES
   POLYMARKET_LIVE_ENABLED=false
   ```
3. 先用**極小資金** + **工單模式**跑 3 天確認真實滑價與手續費，確定長期穩定正期望值後，再評估切換至自動模式。

---

## 六、常見問題 3 秒排解

| 狀況 | 原因與解法 |
| :--- | :--- |
| 瀏覽器顯示 `ERR_CONNECTION_REFUSED` | 後端或前端沒開，雙擊專案根目錄的 `start.bat` 重新一鍵啟動即可。 |
| 網頁跳出密碼登入畫面 | 表示 `backend/.env` 已設定 `DASHBOARD_PASSWORD`，輸入該密碼即可解鎖。 |
| 點「分析 →」顯示量化觀望沒下單 | 這是正常保護機制！代表該標的尚未跌到高勝率買點（如 `4H 布林下軌` 或 `1D RSI2 < 15`），系統自動省下 LLM 額度並拒絕追高。 |
| 想清空測試網倉位、損益歸零重測 | 點頂部「**清除歷史紀錄**」→ 勾選「**重置帳戶**」→ 確認，系統會自動平掉測試網所有持倉與掛單並將損益歸零。 |
| 開機後收到 Telegram「對帳告警」 | 表示交易所異常或連線失敗，系統已自動保護本金；也可點頂部「**同步**」按鈕立即手動對帳。 |
