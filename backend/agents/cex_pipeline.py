"""Quant-First + AI-Veto pipeline for Crypto & US Stocks/ETFs.

Entry, Stop-Loss, and Take-Profit are generated strictly by backtest-proven quantitative
formulas (`agents/quant_strategies.py`). When a quantitative buy signal fires, a single
structured LLM call (`AiVetoDecision`) checks News RSS, SEC EDGAR Form 4/8-K, and US Macro
(VIX / 10Y Yield) to APPROVE, REDUCE_HALF, or VETO black-swan landmines.
"""

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, Field

from adapters.alpaca_stock_plugin import is_us_stock_symbol
from adapters.cex_plugin import CexMarketSnapshot
from adapters.models import (
    ExecutionMode,
    ExecutionTicket,
    FeedEvent,
    MarketType,
    NodeStatus,
    OrderRequest,
    TicketStatus,
    new_id,
    utc_now_iso,
)
from agents.quant_strategies import evaluate_quant_signal
from core.risk_manager import evaluate_trade_risk

if TYPE_CHECKING:
    from agents.orchestrator import LiveCexOrchestrator

logger = logging.getLogger(__name__)


class AnalystReport(BaseModel):
    bias: Literal["BULLISH", "BEARISH", "NEUTRAL"]
    summary_zh: str = Field(description="Plain Traditional Chinese summary in 1-2 sentences.")


class DebateArgument(BaseModel):
    argument_zh: str = Field(description="Plain Traditional Chinese argument in 1-2 sentences.")


class ChiefDecision(BaseModel):
    action: Literal["BUY", "SELL", "HOLD"]
    confidence: float = Field(ge=0.0, le=1.0)
    size_usd: float = Field(ge=0.0)
    stop_loss_pct: float = Field(ge=0.5, le=8.0)
    take_profit_pct: float = Field(ge=0.8, le=15.0)
    reason_zh: str = Field(description="Plain Traditional Chinese explanation in 1-2 sentences.")


class AiVetoDecision(BaseModel):
    """Single-call AI Risk & Event Veto Officer output reviewing a verified quantitative signal."""

    verdict: Literal["APPROVE", "REDUCE_HALF", "VETO"]
    confidence: float = Field(ge=0.0, le=1.0)
    bull_case_zh: str = Field(description="1 concise Traditional Chinese sentence supporting the quant setup.")
    bear_risk_zh: str = Field(description="1 concise Traditional Chinese sentence noting news/SEC/macro risks.")
    reason_zh: str = Field(description="1-2 concise Traditional Chinese sentences explaining APPROVE, REDUCE_HALF, or VETO.")


def format_snapshot_prompt(s: CexMarketSnapshot) -> str:
    """Format a CEX/Stock snapshot into structured context for the AI Veto Officer."""
    lines = [
        f"Exchange: {s.exchange}",
        f"Symbol: {s.symbol}",
        f"Last Price: ${s.price:,.4f}",
        f"Multi-Timeframe Change: 15m {s.change_15m_pct:+.3f}% | 1h {s.change_1h_pct:+.2f}% | 4h {s.change_4h_pct:+.2f}% | 24h {s.change_24h_pct:+.2f}%",
        f"4h Trend: {s.trend_4h} | 4h Support: ${s.support_4h:,.4f} | 4h Resistance: ${s.resistance_4h:,.4f}",
        f"15m EMA20: {s.ema20:,.4f} | EMA50: {s.ema50:,.4f} | RSI(14): {s.rsi14} | ATR(14): {s.atr_14_pct:.2f}%",
        f"Volume Ratio (vs 20-bar avg): {s.volume_ratio}x",
    ]
    if s.spread_pct is not None and s.orderbook_bid_ratio is not None:
        lines.append(
            f"Orderbook (Top-10): Spread {s.spread_pct:.4f}% | Bid/Total Volume Imbalance {s.orderbook_bid_ratio * 100:.1f}% bids"
        )
    if s.btc_change_1h_pct is not None and s.btc_trend_4h is not None:
        lines.append(f"BTC Macro Regime: 1h {s.btc_change_1h_pct:+.2f}% | 4h {s.btc_trend_4h}")
    if s.fear_greed_value is not None and s.fear_greed_label is not None:
        lines.append(f"Crypto Fear & Greed Index: {s.fear_greed_value}/100 ({s.fear_greed_label})")
    if s.news_headlines:
        headlines = "\n".join(f"  - {h}" for h in s.news_headlines)
        lines.append(f"Recent News:\n{headlines}")
    if s.sec_intel:
        lines.append(s.sec_intel)
    if s.macro_intel:
        lines.append(s.macro_intel)
    lines.append(f"Min Notional: ${s.min_notional_usd:.2f}")
    return "\n".join(lines)


async def pick_best_cex_symbol(orch: LiveCexOrchestrator) -> str:
    """Prioritize pullback / oversold non-held symbols suited for BB/RSI2/Pullback quant entries."""
    open_positions = await orch._broker.list_open_positions()
    held_symbols = {p.symbol for p in open_positions if p.market == MarketType.CEX}
    now_mono = time.monotonic()

    active_universe = list(orch._symbols)
    if orch._stock_plugin is not None and orch._stock_symbols:
        if await orch._stock_plugin.is_market_open():
            active_universe.extend(orch._stock_symbols)

    candidates = [
        sym
        for sym in active_universe
        if sym not in held_symbols
        and (now_mono - orch._cex_last_run.get(sym, 0.0)) >= orch._cex_cooldown_sec
        and orch._sl_cooldown_until.get(sym, 0.0) <= now_mono
    ]
    if not candidates:
        candidates = [
            sym
            for sym in active_universe
            if sym not in held_symbols and orch._sl_cooldown_until.get(sym, 0.0) <= now_mono
        ]
    if not candidates:
        candidates = [sym for sym in active_universe if sym not in held_symbols] or active_universe

    if orch.market_quotes:
        # Sort by most negative 24h change first so oversold dips (RSI2 / BB lower band / pullbacks) are scanned promptly
        ranked = sorted(
            candidates,
            key=lambda s: orch.market_quotes[s].change_24h_pct if s in orch.market_quotes else 0.0,
        )
        chosen = ranked[0]
    else:
        chosen = candidates[orch._symbol_cursor % len(candidates)]
        orch._symbol_cursor += 1

    orch._cex_last_run[chosen] = now_mono
    return chosen


async def run_cex_symbol_cycle(orch: LiveCexOrchestrator, symbol: str, force: bool) -> None:
    """Execute Quant-First signal check -> 1-call AI Veto filter -> RiskManager -> Execution Gate."""
    if orch._run_lock.locked():
        return
    async with orch._run_lock:
        is_stock = is_us_stock_symbol(symbol)
        try:
            if is_stock:
                if orch._stock_plugin is None or not orch._stock_plugin.enabled:
                    raise RuntimeError("Alpaca 美股行情插件未啟用。")
                snapshot = await orch._stock_plugin.fetch_market_snapshot(symbol)
            else:
                snapshot = await orch._cex.fetch_market_snapshot(symbol)
            orch._consecutive_api_errors = 0
        except Exception as exc:
            orch._consecutive_api_errors += 1
            logger.warning("CEX/Stock snapshot failed", extra={"symbol": symbol, "error": str(exc)})
            await orch._set_node(
                "trigger",
                NodeStatus.BLOCKED,
                f"讀取 {symbol} 行情失敗（連續第 {orch._consecutive_api_errors} 次）：{exc}",
                "行情異常",
                None,
                0.0,
            )
            return

        if not force:
            sl_until = orch._sl_cooldown_until.get(symbol, 0.0)
            if sl_until > time.monotonic():
                remain_min = max(1, int((sl_until - time.monotonic()) // 60) + 1)
                await orch._set_node(
                    "trigger",
                    NodeStatus.IDLE,
                    f"{symbol} 剛觸發停損冷卻中（剩約 {remain_min} 分鐘），暫不進場。",
                    "停損冷卻",
                    None,
                    0.0,
                )
                return

        # 1. Pure-Python Backtest-Proven Quantitative Signal Engine ($0 LLM)
        quant_sig = evaluate_quant_signal(snapshot)
        venue_label = "ALPACA 美股" if is_stock else orch._cex.exchange_id.upper()

        if not quant_sig.triggered:
            if not force:
                await orch._set_node("trigger", NodeStatus.IDLE, quant_sig.reason_zh, "量化引擎", None, 0.0)
                return
            # Manual inspection ("分析 ->" button): display exact quant readings without forcing a negative-EV trade
            await orch._reset_pipeline(f"{venue_label} {symbol}", MarketType.CEX)
            await orch._set_node("trigger", NodeStatus.PASSED, f"手動量化體檢：{symbol}", "手動體檢", None, 0.0)
            await orch._set_node(
                "cex_analyst",
                NodeStatus.PASSED,
                f"[純量化診斷 · $0 LLM] {quant_sig.reason_zh}",
                "量化引擎",
                None,
                0.0,
            )
            await orch._set_node(
                "chief",
                NodeStatus.PASSED,
                "未達回測勝出買點（4H 布林下軌 / 1D RSI2<15 / 1H 多頭回踩），嚴守量化紀律觀望不強行開單。",
                "量化觀望",
                0.5,
                0.0,
            )
            await orch._set_node("risk", NodeStatus.PASSED, "無需下單，零 LLM 消耗。", "觀望", 0.5, 0.0)
            return

        await orch._reset_pipeline(f"{venue_label} {symbol} [{quant_sig.strategy_id}]", MarketType.CEX)
        await orch._set_node("trigger", NodeStatus.PASSED, quant_sig.reason_zh, "量化買點", None, 0.0)
        await orch._set_node(
            "cex_analyst",
            NodeStatus.PASSED,
            f"[{quant_sig.strategy_id} · 歷史勝率 {quant_sig.historical_win_rate_hint}] {quant_sig.detail_zh}",
            "量化專武",
            None,
            0.0,
        )

        # 2. Deterministic skfolio HRP Risk-Parity Sizing
        balance, initial_balance, daily_cost = await orch._db.get_account_state()
        equity = await orch._broker.compute_equity()
        max_single_pct = orch._risk_config.max_single_risk_pct
        default_size_usd = round(equity * (min(3.5, max_single_pct * 0.7) / 100.0), 2)
        base_size_usd = default_size_usd
        hrp_note = ""
        if orch._portfolio_optimizer is not None:
            universe = list(orch._symbols) + list(orch._stock_symbols)
            hrp_w_pct, hrp_size = await orch._portfolio_optimizer.recommend_size_usd(
                symbol=symbol,
                symbols=universe,
                equity_usd=equity,
            )
            if hrp_w_pct is not None and hrp_size is not None:
                base_size_usd = hrp_size
                hrp_note = f"（HRP 權重 {hrp_w_pct:.1f}%）"

        max_allowed_usd = round(equity * (max_single_pct / 100.0), 2)
        base_size_usd = max(snapshot.min_notional_usd, min(max_allowed_usd, base_size_usd))

        # 3. Single-Call AI Event & Fundamental Veto Officer (saves 75% LLM quota vs 4-call debate)
        verdict: Literal["APPROVE", "REDUCE_HALF", "VETO"] = "APPROVE"
        confidence = 0.78
        bull_zh = f"通過回測勝出策略 {quant_sig.strategy_id}（歷史勝率 {quant_sig.historical_win_rate_hint}）。"
        bear_zh = "留意突發總經與消息面波動，嚴格執行量化硬停損。"
        chief_reason_zh = f"量化信號 {quant_sig.strategy_id} 觸發，無重大利空，照公式執行{hrp_note}。"

        if orch._llm.enabled and daily_cost < orch._risk_config.daily_llm_budget_usd:
            market_context = format_snapshot_prompt(snapshot)
            if orch._macro_plugin is not None:
                macro_snap = await orch._macro_plugin.fetch_macro_snapshot()
                if macro_snap is not None:
                    market_context = f"{market_context}\n{macro_snap.to_prompt_line()}"

            lessons = await orch._db.list_recent_closed_lessons(4, market=MarketType.CEX.value)
            lessons_text = "\n".join(f"- {item}" for item in lessons) if lessons else "尚無歷史平倉教訓。"

            await orch._set_node("chief", NodeStatus.RUNNING, f"{orch._llm.model} 避雷審查官正在掃描新聞、SEC 公告與總經風險...", "AI 避雷官", None, 0.0)
            try:
                veto_res = await orch._llm.generate_structured(
                    system_instruction=(
                        "You are the Risk & Black-Swan Veto Officer for a quantitative trading desk. "
                        "A backtest-proven quantitative strategy has ALREADY triggered a high-win-rate BUY setup with fixed mathematical Stop-Loss and Take-Profit. "
                        "Do NOT second-guess technical indicators (oversold dips look scary by design!). "
                        "ONLY check News Headlines, SEC EDGAR Form 4/8-K filings, and US Macro (VIX/10Y) for SEVERE fundamental landmines: "
                        "choose VETO only if there is a major black swan (hack, bankruptcy, SEC lawsuit, disastrous earnings crash, fraud); "
                        "choose REDUCE_HALF if macro VIX >= 25 or moderate news uncertainty exists; "
                        "otherwise choose APPROVE so the proven quant edge executes cleanly. Respond in concise Traditional Chinese."
                    ),
                    user_prompt=(
                        f"Quant Signal: {quant_sig.strategy_id} ({quant_sig.historical_win_rate_hint})\n"
                        f"Signal Detail: {quant_sig.detail_zh}\n"
                        f"Planned HRP Size: ${base_size_usd:.2f}{hrp_note}\n"
                        f"Context & Filings:\n{market_context}\n"
                        f"Recent Closed Lessons:\n{lessons_text}"
                    ),
                    response_model=AiVetoDecision,
                )
                parsed = veto_res.parsed
                verdict = parsed.verdict
                confidence = parsed.confidence
                bull_zh = parsed.bull_case_zh
                bear_zh = parsed.bear_risk_zh
                chief_reason_zh = f"[{verdict} · {quant_sig.strategy_id}] {parsed.reason_zh}"
                await orch._db.save_agent_run(
                    new_id("run"),
                    symbol,
                    "ai_veto",
                    veto_res.model_used,
                    chief_reason_zh,
                    veto_res.input_tokens,
                    veto_res.output_tokens,
                    veto_res.cost_usd,
                )
                await orch._set_node("bull", NodeStatus.PASSED, bull_zh, "量化優勢", None, 0.0)
                await orch._set_node("bear", NodeStatus.PASSED, bear_zh, "風險掃描", None, 0.0)
                await orch._set_node(
                    "chief",
                    NodeStatus.PASSED,
                    f"{chief_reason_zh}（信心 {int(confidence * 100)}% · {veto_res.model_used}）",
                    "AI 避雷官",
                    confidence,
                    veto_res.cost_usd,
                )
            except Exception as exc:
                logger.warning("AI Veto check failed, proceeding with pure-quant signal", extra={"symbol": symbol, "error": str(exc)})
                await orch._set_node("bull", NodeStatus.PASSED, bull_zh, "量化優勢", None, 0.0)
                await orch._set_node("bear", NodeStatus.PASSED, bear_zh, "風險掃描", None, 0.0)
                await orch._set_node(
                    "chief",
                    NodeStatus.PASSED,
                    f"[純量化放行] AI 避雷暫時連線逾時，依回測量化公式與硬停損執行。",
                    "純量化放行",
                    confidence,
                    0.0,
                )
        else:
            await orch._set_node("bull", NodeStatus.PASSED, bull_zh, "量化優勢", None, 0.0)
            await orch._set_node("bear", NodeStatus.PASSED, bear_zh, "風險掃描", None, 0.0)
            await orch._set_node("chief", NodeStatus.PASSED, chief_reason_zh, "純量化放行", confidence, 0.0)

        if verdict == "VETO":
            veto_msg = f"AI 避雷官一票否決 {symbol} 進場：{chief_reason_zh}"
            await orch._set_node("risk", NodeStatus.BLOCKED, veto_msg, "AI 避雷否決", confidence, 0.0)
            await orch._bus.emit(
                FeedEvent(
                    id=new_id("evt"),
                    timestamp=utc_now_iso(),
                    type="STEP_BLOCKED",
                    market=MarketType.CEX,
                    tag="AI 避雷否決",
                    message=veto_msg,
                    node_id="risk",
                    status=NodeStatus.BLOCKED,
                    token_cost=0.0,
                    data={},
                ),
                persist=True,
            )
            return

        size_usd = (
            max(snapshot.min_notional_usd, round(base_size_usd * 0.5, 2))
            if verdict == "REDUCE_HALF"
            else round(base_size_usd, 2)
        )
        stop_loss = quant_sig.stop_loss
        take_profit = quant_sig.take_profit
        trade_side = quant_sig.side

        # 4. Pure-Python Deterministic RiskManager
        open_positions = await orch._broker.list_open_positions()
        balance, initial_balance, daily_cost = await orch._db.get_account_state()
        equity = await orch._broker.compute_equity()

        risk = evaluate_trade_risk(
            market=MarketType.CEX,
            symbol=symbol,
            size_usd=size_usd,
            entry_price=snapshot.price,
            stop_loss=stop_loss,
            take_profit=take_profit,
            min_notional_usd=snapshot.min_notional_usd,
            balance_usd=balance,
            equity_usd=equity,
            initial_balance_usd=initial_balance,
            daily_llm_cost_usd=daily_cost,
            consecutive_api_errors=orch._consecutive_api_errors,
            open_positions=open_positions,
            config=orch._risk_config,
            side=trade_side,
        )
        if not risk.approved:
            await orch._set_node("risk", NodeStatus.BLOCKED, risk.reason, "風控攔截", None, 0.0)
            await orch._bus.emit(
                FeedEvent(
                    id=new_id("evt"),
                    timestamp=utc_now_iso(),
                    type="STEP_BLOCKED",
                    market=MarketType.CEX,
                    tag="風控攔截",
                    message=risk.reason,
                    node_id="risk",
                    status=NodeStatus.BLOCKED,
                    token_cost=0.0,
                    data={},
                ),
                persist=True,
            )
            if risk.circuit_breaker_tripped:
                await orch._notifier.send(f"[Agentic Trading 熔斷] {risk.reason}")
            return

        await orch._set_node("risk", NodeStatus.PASSED, risk.reason, "風控通過", None, 0.0)

        # 5. Execution Gate (Ticket Mode vs Auto Mode)
        client_order_id = new_id("ord")
        title = f"{venue_label} {symbol} [{quant_sig.strategy_id}]"
        if orch.execution_mode == ExecutionMode.TICKET:
            ticket = ExecutionTicket(
                id=new_id("tkt"),
                client_order_id=client_order_id,
                market=MarketType.CEX,
                symbol=symbol,
                title=title,
                side=trade_side,
                entry_price=snapshot.price,
                size_usd=size_usd,
                stop_loss=stop_loss,
                take_profit=take_profit,
                confidence=confidence,
                bull_summary=bull_zh,
                bear_summary=bear_zh,
                chief_reason=chief_reason_zh,
                status=TicketStatus.PENDING,
                created_at=utc_now_iso(),
            )
            await orch._set_node(
                "gate", NodeStatus.RUNNING, f"已產生量化工單 {ticket.id}，等待人工核准...", "待審工單", confidence, 0.0
            )
            await orch._broker.create_ticket(ticket)
            await orch._notifier.send(
                f"[待審量化工單] {title} ${size_usd:.0f} @ ${snapshot.price:,.2f} (SL {stop_loss} / TP {take_profit})"
            )
        else:
            order = OrderRequest(
                client_order_id=client_order_id,
                market=MarketType.CEX,
                symbol=symbol,
                title=title,
                side=trade_side,
                entry_price=snapshot.price,
                size_usd=size_usd,
                stop_loss=stop_loss,
                take_profit=take_profit,
                reason=chief_reason_zh,
            )
            await orch._broker.place_order(order)
            await orch._set_node(
                "gate", NodeStatus.PASSED, f"量化自動成交：{symbol} ${size_usd:.0f} @ ${snapshot.price:,.2f}", "自動成交", confidence, 0.0
            )
            await orch._notifier.send(
                f"[量化自動成交] {title} ${size_usd:.0f} @ ${snapshot.price:,.2f}"
            )
