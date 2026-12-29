"""Automated safety test suite covering Phase 3 & Phase 4 critical invariants."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from adapters.kalshi_plugin import (
    KalshiPlugin,
    price_to_cents,
    sign_kalshi_request,
    size_usd_to_contracts,
)
from adapters.models import (
    MarketType,
    OrderRequest,
    Position,
    PositionStatus,
    TradeSide,
    TradingMode,
    utc_now_iso,
)
from adapters.polymarket_plugin import (
    PolymarketMarketSnapshot,
    _compute_hours_to_expiry,
    _parse_json_list,
)
from agents.trigger import evaluate_polymarket_trigger
from core.alpaca_broker import (
    AlpacaBroker,
    to_alpaca_crypto_symbol,
    to_alpaca_position_symbol,
)
from core.auth import issue_token, verify_password, verify_token
from core.database import Database
from core.event_bus import EventBus
from core.live_broker import ExchangeSnapshot, ExternalPosition, LiveBroker
from core.notifier import TelegramNotifier
from core.reconciler import ExchangeReconciler
from core.risk_manager import RiskConfig, evaluate_trade_risk
from scripts.backup_sqlite import backup_sqlite


class Phase4SafetyTests(unittest.IsolatedAsyncioTestCase):
    def test_polymarket_parsers_and_trigger(self) -> None:
        self.assertEqual(_parse_json_list('["Yes", "No"]'), ["Yes", "No"])
        self.assertEqual(_parse_json_list("invalid-json"), [])
        self.assertIsNone(_compute_hours_to_expiry(None))

        illiquid = PolymarketMarketSnapshot(
            market_id="1",
            slug="test",
            question="Will X happen?",
            yes_token_id="y",
            no_token_id="n",
            yes_price=0.52,
            no_price=0.48,
            spread=0.01,
            volume_24h=5000.0,
            liquidity=2000.0,
            end_date=None,
            hours_to_expiry=48.0,
            news_headlines=[],
            updated_at=utc_now_iso(),
        )
        res = evaluate_polymarket_trigger(
            illiquid, min_liquidity_usd=10000.0, force=False,
            now_monotonic=1000.0, last_analyzed_at=None, last_yes_price=None,
            cooldown_sec=1800.0, min_price_move=0.02,
        )
        self.assertFalse(res.should_wake_llm)
        forced = evaluate_polymarket_trigger(
            illiquid, min_liquidity_usd=10000.0, force=True,
            now_monotonic=1000.0, last_analyzed_at=None, last_yes_price=None,
            cooldown_sec=1800.0, min_price_move=0.02,
        )
        self.assertTrue(forced.should_wake_llm)

        liquid = PolymarketMarketSnapshot(
            market_id="2", slug="liq", question="Will Y happen?",
            yes_token_id="y", no_token_id="n", yes_price=0.52, no_price=0.48,
            spread=0.01, volume_24h=50000.0, liquidity=25000.0, end_date=None,
            hours_to_expiry=48.0, news_headlines=[], updated_at=utc_now_iso(),
        )
        # Within 30m cooldown and <2% move -> skipped for $0
        cooled = evaluate_polymarket_trigger(
            liquid, min_liquidity_usd=10000.0, force=False,
            now_monotonic=1500.0, last_analyzed_at=1000.0, last_yes_price=0.51,
            cooldown_sec=1800.0, min_price_move=0.02,
        )
        self.assertFalse(cooled.should_wake_llm)
        # Within 30m cooldown but >=2% price jump -> wakes LLM immediately
        jumped = evaluate_polymarket_trigger(
            liquid, min_liquidity_usd=10000.0, force=False,
            now_monotonic=1500.0, last_analyzed_at=1000.0, last_yes_price=0.49,
            cooldown_sec=1800.0, min_price_move=0.02,
        )
        self.assertTrue(jumped.should_wake_llm)
        # Past 30m cooldown -> wakes LLM
        expired_cd = evaluate_polymarket_trigger(
            liquid, min_liquidity_usd=10000.0, force=False,
            now_monotonic=2900.0, last_analyzed_at=1000.0, last_yes_price=0.52,
            cooldown_sec=1800.0, min_price_move=0.02,
        )
        self.assertTrue(expired_cd.should_wake_llm)

    def test_dual_market_exposure_and_binary_bounds(self) -> None:
        cfg = RiskConfig(10.0, 50.0, 5.0, 2.0, 3)

        bad_tp = evaluate_trade_risk(
            MarketType.POLYMARKET, "PM-1", 50.0, 0.55, 0.40, 1.05, 5.0,
            1000.0, 1000.0, 1000.0, 0.0, 0, [], cfg,
        )
        self.assertFalse(bad_tp.approved)

        open_cex = [
            Position(
                id="p1", client_order_id="c1", market=MarketType.CEX, symbol="BTC/USDT",
                title="BTC", side=TradeSide.BUY, entry_price=100.0, current_price=100.0,
                size_usd=460.0, stop_loss=90.0, take_profit=120.0, pnl_usd=0.0, pnl_pct=0.0,
                status=PositionStatus.OPEN, opened_at=utc_now_iso(), closed_at=None, expires_at=None,
            )
        ]
        blocked_exp = evaluate_trade_risk(
            MarketType.POLYMARKET, "PM-2", 50.0, 0.55, 0.40, 0.75, 5.0,
            540.0, 1000.0, 1000.0, 0.0, 0, open_cex, cfg,
        )
        self.assertFalse(blocked_exp.approved)

    async def test_daily_llm_cost_rollover_and_backup(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "desk.db"
            db = Database(db_path)
            await db.connect(1000.0)
            await db.add_llm_cost(1.80)
            _, _, before = await db.get_account_state()
            self.assertAlmostEqual(before, 1.80, places=2)

            conn = db._require_conn()
            await conn.execute(
                "UPDATE account_state SET daily_llm_date = ? WHERE id = 1",
                ("2020-01-01",),
            )
            await conn.commit()

            _, _, after = await db.get_account_state()
            self.assertEqual(after, 0.0)

            backup_file = backup_sqlite(db_path, Path(td) / "backups", keep_last=5)
            self.assertTrue(backup_file.exists())
            self.assertGreater(backup_file.stat().st_size, 0)
            await db.close()

    async def test_live_broker_locks_and_reconciler_orphan_detection(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = Database(Path(td) / "live.db")
            await db.connect(1000.0)
            bus = EventBus(db)
            notifier = TelegramNotifier("", "")

            with self.assertRaises(RuntimeError):
                LiveBroker(db, bus, notifier, TradingMode.LIVE, "binanceus", "k", "s", "", False, "")

            with self.assertRaises(RuntimeError):
                LiveBroker(db, bus, notifier, TradingMode.TESTNET, "binanceus", "", "", "", False, "")

            lb = LiveBroker(
                db, bus, notifier, TradingMode.TESTNET, "binanceus", "k", "s", "", False, ""
            )
            with self.assertRaises(RuntimeError):
                await lb.place_order(
                    OrderRequest(
                        client_order_id="ord_pm", market=MarketType.POLYMARKET, symbol="PM-1",
                        title="PM", side=TradeSide.YES, entry_price=0.5, size_usd=20.0,
                        stop_loss=0.35, take_profit=0.75, reason="test", expires_at=None,
                    )
                )

            paused_calls: list[tuple[bool, str]] = []

            async def fake_pause(paused: bool, source: str) -> None:
                paused_calls.append((paused, source))

            async def fake_fetch(symbols: list[str]) -> ExchangeSnapshot:
                return ExchangeSnapshot(
                    free_quote_usd=920.0,
                    asset_totals={"USDT": 920.0},
                    open_order_client_ids=["ord_orphan_sl"],
                    open_order_symbols=["BTC/USDT"],
                )

            lb.fetch_exchange_state = fake_fetch  # type: ignore[method-assign]
            reconciler = ExchangeReconciler(db, bus, lb, notifier, ["BTC/USDT"], fake_pause)
            warnings = await reconciler.reconcile()
            self.assertEqual(len(warnings), 1)
            self.assertEqual(paused_calls, [(True, "Reconciler 對帳異常")])
            bal, _, _ = await db.get_account_state()
            self.assertEqual(bal, 920.0)

            await lb.close()
            await db.close()

    def test_hmac_dashboard_auth(self) -> None:
        secret = "test-secret-key"
        self.assertTrue(verify_password("mypass", "mypass"))
        self.assertFalse(verify_password("wrong", "mypass"))

        valid_token = issue_token(secret, ttl_seconds=60)
        self.assertTrue(verify_token(valid_token, secret))
        self.assertFalse(verify_token(valid_token, "other-secret"))

        expired_token = issue_token(secret, ttl_seconds=-10)
        self.assertFalse(verify_token(expired_token, secret))

    async def test_alpaca_broker_symbol_mapping_locks_and_reconcile(self) -> None:
        self.assertEqual(to_alpaca_crypto_symbol("BTC/USDT"), "BTC/USD")
        self.assertEqual(to_alpaca_position_symbol("ETH/USDT"), "ETHUSD")

        with tempfile.TemporaryDirectory() as td:
            db = Database(Path(td) / "alpaca.db")
            await db.connect(1000.0)
            bus = EventBus(db)
            notifier = TelegramNotifier("", "")

            # Live lock without LIVE_TRADING_CONFIRM=YES
            with self.assertRaises(RuntimeError):
                AlpacaBroker(db, bus, notifier, TradingMode.LIVE, "k", "s", "")

            # Missing API key lock
            with self.assertRaises(RuntimeError):
                AlpacaBroker(db, bus, notifier, TradingMode.TESTNET, "", "", "")

            ab = AlpacaBroker(db, bus, notifier, TradingMode.TESTNET, "pk", "ps", "")
            self.assertEqual(ab.broker_label, "alpaca-paper")

            paused_calls: list[tuple[bool, str]] = []

            async def fake_pause(paused: bool, source: str) -> None:
                paused_calls.append((paused, source))

            async def fake_fetch(symbols: list[str]) -> ExchangeSnapshot:
                return ExchangeSnapshot(
                    free_quote_usd=100000.0,
                    asset_totals={"USD": 100000.0},
                    open_order_client_ids=[],
                    open_order_symbols=[],
                )

            ab.fetch_exchange_state = fake_fetch  # type: ignore[method-assign]

            async def fake_alpaca_pos() -> list[ExternalPosition]:
                return [
                    ExternalPosition(
                        market=MarketType.CEX, symbol="SOL/USDT", title="Alpaca SOL",
                        side=TradeSide.BUY, entry_price=150.0, current_price=155.0,
                        size_usd=3000.0, pnl_usd=100.0, pnl_pct=3.33,
                        stop_loss=145.5, take_profit=157.5, expires_at=None,
                    )
                ]

            ab.fetch_open_positions_detail = fake_alpaca_pos  # type: ignore[method-assign]
            rec = ExchangeReconciler(db, bus, ab, notifier, ["BTC/USDT"], fake_pause)
            warnings = await rec.reconcile()
            self.assertEqual(warnings, [])
            self.assertEqual(paused_calls, [])
            bal, _, _ = await db.get_account_state()
            self.assertEqual(bal, 100000.0)
            synced = await db.list_open_positions()
            self.assertEqual(len(synced), 1)
            self.assertEqual(synced[0].symbol, "SOL/USDT")

            await ab.close()
            await db.close()

    async def test_kalshi_plugin_signing_cents_and_live_lock(self) -> None:
        from cryptography.hazmat.primitives.asymmetric import rsa

        self.assertEqual(price_to_cents(0.52), 52)
        self.assertEqual(price_to_cents(0.001), 1)
        self.assertEqual(price_to_cents(1.2), 99)
        self.assertEqual(size_usd_to_contracts(50.0, 0.25), 200)

        # Live lock without LIVE_TRADING_CONFIRM=YES
        with self.assertRaises(RuntimeError):
            KalshiPlugin("live", "key-id", "", "", 10.0)

        # Demo plugin without key loads cleanly in read-only mode
        kp = KalshiPlugin("demo", "", "", "", 10.0)
        self.assertFalse(kp.can_trade)
        self.assertEqual(kp.label, "Kalshi 模擬盤")
        await kp.close()

        # RSA-PSS signature returns non-empty base64 string
        ephemeral_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        sig = sign_kalshi_request(ephemeral_key, "1700000000000", "POST", "/trade-api/v2/portfolio/orders")
        self.assertTrue(len(sig) > 40)

    def test_binomial_and_black_scholes_binary_pricer(self) -> None:
        from agents.binary_pricer import (
            compute_annualized_vol_from_closes,
            parse_crypto_price_question,
            price_binary_option,
        )

        q1 = parse_crypto_price_question("Will Bitcoin be above $90,000 on Dec 31?")
        self.assertIsNotNone(q1)
        assert q1 is not None
        self.assertEqual(q1.symbol, "BTC/USDT")
        self.assertEqual(q1.direction, "above")
        self.assertEqual(q1.strike_price, 90000.0)

        q2 = parse_crypto_price_question("Will ETH drop below $2.5k before Friday?")
        self.assertIsNotNone(q2)
        assert q2 is not None
        self.assertEqual(q2.symbol, "ETH/USDT")
        self.assertEqual(q2.direction, "below")
        self.assertEqual(q2.strike_price, 2500.0)

        self.assertIsNone(parse_crypto_price_question("Will the Fed cut rates in May?"))

        # Binomial tree and Black-Scholes must closely agree (< 0.015 difference)
        res_itm = price_binary_option(
            spot_price=92000.0,
            strike_price=90000.0,
            hours_to_expiry=24.0,
            annual_vol=0.60,
            direction="above",
            market_yes_price=0.55,
            min_edge_pct=4.0,
            steps=100,
        )
        self.assertLess(abs(res_itm.binomial_yes_prob - res_itm.bs_yes_prob), 0.015)
        self.assertGreater(res_itm.fair_yes_prob, 0.70)
        self.assertEqual(res_itm.recommended_side, "YES")

        # Realized vol stays clamped inside [0.25, 2.50]
        vol = compute_annualized_vol_from_closes([100.0, 101.0, 99.5, 100.8, 102.1, 101.2, 103.0])
        self.assertGreaterEqual(vol, 0.25)
        self.assertLessEqual(vol, 2.50)

    async def test_trailing_stop_long_and_short(self) -> None:
        from adapters.models import OrderRequest, PositionStatus
        from core.paper_broker import PaperBroker

        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "trailing.db")
            await db.connect(10000.0)
            bus = EventBus(db)
            broker = PaperBroker(db, bus)

            # Long: +1.2% locks breakeven, +2.5% ratchets 1.0% trail, pullback closes in profit
            long_pos = await broker.place_order(
                OrderRequest(
                    client_order_id="ord_trail_long",
                    market=MarketType.CEX,
                    symbol="BTC/USDT",
                    title="BTC Long",
                    side=TradeSide.BUY,
                    entry_price=100.0,
                    size_usd=1000.0,
                    stop_loss=97.0,
                    take_profit=110.0,
                    reason="test",
                )
            )
            step1 = await broker.mark_position_price(long_pos.id, 101.5)
            self.assertAlmostEqual(step1.stop_loss, 100.15, places=3)
            step2 = await broker.mark_position_price(long_pos.id, 104.0)
            self.assertAlmostEqual(step2.stop_loss, 102.96, places=2)
            closed_long = await broker.mark_position_price(long_pos.id, 102.5)
            self.assertEqual(closed_long.status, PositionStatus.CLOSED)
            self.assertGreater(closed_long.pnl_usd, 0.0)

            # Short: -1.5% locks breakeven below entry, -4.0% ratchets 1.0% trail down, bounce closes in profit
            short_pos = await broker.place_order(
                OrderRequest(
                    client_order_id="ord_trail_short",
                    market=MarketType.CEX,
                    symbol="NVDA",
                    title="NVDA Short",
                    side=TradeSide.SELL,
                    entry_price=100.0,
                    size_usd=1000.0,
                    stop_loss=103.0,
                    take_profit=90.0,
                    reason="test",
                )
            )
            s_step1 = await broker.mark_position_price(short_pos.id, 98.5)
            self.assertAlmostEqual(s_step1.stop_loss, 99.85, places=3)
            s_step2 = await broker.mark_position_price(short_pos.id, 96.0)
            self.assertAlmostEqual(s_step2.stop_loss, 96.96, places=2)
            closed_short = await broker.mark_position_price(short_pos.id, 97.2)
            self.assertEqual(closed_short.status, PositionStatus.CLOSED)
            self.assertGreater(closed_short.pnl_usd, 0.0)

            await db.close()

    async def test_reconciler_dedupe_and_kalshi_resting_protection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "reconcile_dedupe.db")
            await db.connect(100000.0)
            bus = EventBus(db)
            notifier = TelegramNotifier("", "")
            ab = AlpacaBroker(db, bus, notifier, TradingMode.TESTNET, "pk", "ps", "")

            # Seed duplicate BTC positions (one real order + one race-condition sync_ duplicate)
            now = utc_now_iso()
            await db.save_position(
                Position(
                    id="pos_real_btc",
                    client_order_id="ord_real_btc",
                    market=MarketType.CEX,
                    symbol="BTC/USDT",
                    title="BTC Real",
                    side=TradeSide.BUY,
                    entry_price=90000.0,
                    current_price=90000.0,
                    size_usd=1000.0,
                    stop_loss=87300.0,
                    take_profit=94500.0,
                    pnl_usd=0.0,
                    pnl_pct=0.0,
                    status=PositionStatus.OPEN,
                    opened_at=now,
                    closed_at=None,
                )
            )
            await db.save_position(
                Position(
                    id="pos_dup_btc",
                    client_order_id="sync_btc_dup",
                    market=MarketType.CEX,
                    symbol="BTC/USDT",
                    title="BTC Dup",
                    side=TradeSide.BUY,
                    entry_price=90000.0,
                    current_price=90000.0,
                    size_usd=1000.0,
                    stop_loss=87300.0,
                    take_profit=94500.0,
                    pnl_usd=0.0,
                    pnl_pct=0.0,
                    status=PositionStatus.OPEN,
                    opened_at=now,
                    closed_at=None,
                )
            )
            # Seed a Kalshi position whose order is still resting on Kalshi
            await db.save_position(
                Position(
                    id="pos_kalshi_rest",
                    client_order_id="ord_kalshi_rest",
                    market=MarketType.POLYMARKET,
                    symbol="PM-KXBTC-TEST",
                    title="Kalshi Resting",
                    side=TradeSide.YES,
                    entry_price=0.50,
                    current_price=0.50,
                    size_usd=10.0,
                    stop_loss=0.35,
                    take_profit=0.75,
                    pnl_usd=0.0,
                    pnl_pct=0.0,
                    status=PositionStatus.OPEN,
                    opened_at=now,
                    closed_at=None,
                )
            )

            async def fake_fetch(_syms: list[str]) -> ExchangeSnapshot:
                return ExchangeSnapshot(
                    free_quote_usd=99000.0,
                    asset_totals={"USD": 99000.0, "BTC": 0.0111},
                    open_order_client_ids=[],
                    open_order_symbols=[],
                )

            async def fake_pos_detail() -> list[ExternalPosition]:
                return [
                    ExternalPosition(
                        market=MarketType.CEX,
                        symbol="BTC/USDT",
                        title="Alpaca BTC",
                        side=TradeSide.BUY,
                        entry_price=90000.0,
                        current_price=91000.0,
                        size_usd=1000.0,
                        pnl_usd=11.11,
                        pnl_pct=1.11,
                        stop_loss=87300.0,
                        take_profit=94500.0,
                        expires_at=None,
                    )
                ]

            async def fake_closed_sells(limit: int = 20) -> list[dict[str, object]]:
                return []

            ab.fetch_exchange_state = fake_fetch  # type: ignore[method-assign]
            ab.fetch_open_positions_detail = fake_pos_detail  # type: ignore[method-assign]
            ab.fetch_recent_closed_sell_trades = fake_closed_sells  # type: ignore[method-assign]

            class FakeKalshi:
                can_trade = True

                async def fetch_balance_usd(self) -> float:
                    return 90.0

                async def fetch_open_positions_detail(self) -> list[ExternalPosition]:
                    return []

                async def fetch_resting_order_tickers(self) -> set[str]:
                    return {"PM-KXBTC-TEST"}

                async def fetch_recent_sell_fills(self, limit: int = 20) -> list[dict[str, object]]:
                    return []

            async def fake_pause(_p: bool, _s: str) -> None:
                return None

            rec = ExchangeReconciler(
                db, bus, ab, notifier, ["BTC/USDT"], fake_pause, kalshi=FakeKalshi()  # type: ignore[arg-type]
            )
            warnings = await rec.reconcile(is_startup=False)
            self.assertEqual(warnings, [])

            open_pos = await db.list_open_positions()
            ids = {p.id for p in open_pos}
            self.assertEqual(ids, {"pos_real_btc", "pos_kalshi_rest"})

            await ab.close()
            await db.close()

    async def test_groq_429_model_rotation(self) -> None:
        from unittest.mock import patch
        import httpx
        from pydantic import BaseModel
        from agents.llm_client import GroqStructuredClient

        class TinyReply(BaseModel):
            verdict: str

        client = GroqStructuredClient(
            api_key="test-key",
            model="model-a",
            fallback_models=["model-b"],
        )
        called_models: list[str] = []

        async def fake_post(_self: httpx.AsyncClient, url: str, **kwargs: object) -> httpx.Response:
            payload = kwargs.get("json", {})
            model_name = str(payload.get("model", "")) if isinstance(payload, dict) else ""
            called_models.append(model_name)
            req = httpx.Request("POST", url)
            if model_name == "model-a":
                return httpx.Response(429, headers={"retry-after": "120"}, request=req)
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": '{"verdict": "rotated_ok"}'}}],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 5},
                },
                request=req,
            )

        with patch.object(httpx.AsyncClient, "post", fake_post):
            res = await client.generate_structured("sys", "usr", TinyReply)

        self.assertEqual(called_models, ["model-a", "model-b"])
        self.assertEqual(res.model_used, "groq/model-b")
        self.assertEqual(res.parsed.verdict, "rotated_ok")
        self.assertEqual(client.model, "model-b")

    async def test_runtime_settings_persistence_and_batch_tickers(self) -> None:
        from adapters.cex_plugin import CexPlugin

        with tempfile.TemporaryDirectory() as tmp:
            db_file = Path(tmp) / "settings.db"
            db1 = Database(db_file)
            await db1.connect(1000.0)
            await db1.set_runtime_setting("paused", "true")
            await db1.set_runtime_setting("execution_mode", "auto_paper")
            await db1.set_runtime_setting("cex_trading_enabled", "false")
            await db1.close()

            # Re-open SQLite to verify settings survive process restart
            db2 = Database(db_file)
            await db2.connect(1000.0)
            saved = await db2.get_runtime_settings()
            self.assertEqual(saved["paused"], "true")
            self.assertEqual(saved["execution_mode"], "auto_paper")
            self.assertEqual(saved["cex_trading_enabled"], "false")
            await db2.close()

        plugin = CexPlugin("binanceus")

        async def fake_fetch_tickers(syms: list[str]) -> dict[str, dict[str, object]]:
            return {
                sym: {"last": 100.0 + idx, "percentage": 1.25, "high": 105.0, "low": 95.0}
                for idx, sym in enumerate(syms)
            }

        plugin._client.fetch_tickers = fake_fetch_tickers  # type: ignore[method-assign]
        quotes = await plugin.fetch_ticker_quotes(["BTC/USDT", "ETH/USDT"])
        self.assertEqual(len(quotes), 2)
        self.assertEqual(quotes[0].symbol, "BTC/USDT")
        self.assertEqual(quotes[0].price, 100.0)
        self.assertEqual(quotes[1].symbol, "ETH/USDT")
        self.assertEqual(quotes[1].price, 101.0)
        await plugin.close()

    async def test_alpaca_stock_bracket_payload_and_leg_cleanup(self) -> None:
        import httpx
        from core.alpaca_broker import build_alpaca_stock_order_payload

        # Long US stock bracket payload
        long_p = build_alpaca_stock_order_payload(
            alpaca_sym="SPY",
            shares=2,
            side=TradeSide.BUY,
            entry_price=500.0,
            stop_loss=490.0,
            take_profit=520.0,
            client_order_id="ord_spy_long",
            use_bracket=True,
        )
        self.assertEqual(long_p["order_class"], "bracket")
        self.assertEqual(long_p["time_in_force"], "gtc")
        self.assertEqual(long_p["stop_loss"], {"stop_price": "490.00"})
        self.assertEqual(long_p["take_profit"], {"limit_price": "520.00"})

        # Short US stock bracket payload
        short_p = build_alpaca_stock_order_payload(
            alpaca_sym="NVDA",
            shares=5,
            side=TradeSide.SELL,
            entry_price=120.0,
            stop_loss=124.0,
            take_profit=112.0,
            client_order_id="ord_nvda_short",
            use_bracket=True,
        )
        self.assertEqual(short_p["order_class"], "bracket")
        self.assertEqual(short_p["side"], "sell")
        self.assertEqual(short_p["stop_loss"], {"stop_price": "124.00"})
        self.assertEqual(short_p["take_profit"], {"limit_price": "112.00"})

        # Invalid bracket bounds fall back safely to simple market order
        bad_p = build_alpaca_stock_order_payload(
            alpaca_sym="SPY",
            shares=1,
            side=TradeSide.BUY,
            entry_price=500.0,
            stop_loss=505.0,
            take_profit=495.0,
            client_order_id="ord_spy_bad",
            use_bracket=True,
        )
        self.assertNotIn("order_class", bad_p)
        self.assertEqual(bad_p["time_in_force"], "day")

        # close_position must cancel open bracket legs BEFORE DELETE /positions/{symbol}
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "bracket_close.db")
            await db.connect(10000.0)
            bus = EventBus(db)
            notifier = TelegramNotifier("", "")
            ab = AlpacaBroker(db, bus, notifier, TradingMode.TESTNET, "pk", "ps", "")

            now = utc_now_iso()
            await db.save_position(
                Position(
                    id="pos_spy_1",
                    client_order_id="ord_spy_long",
                    market=MarketType.CEX,
                    symbol="SPY",
                    title="SPY Long",
                    side=TradeSide.BUY,
                    entry_price=500.0,
                    current_price=505.0,
                    size_usd=1000.0,
                    stop_loss=490.0,
                    take_profit=520.0,
                    pnl_usd=10.0,
                    pnl_pct=1.0,
                    status=PositionStatus.OPEN,
                    opened_at=now,
                    closed_at=None,
                )
            )

            call_log: list[str] = []

            async def fake_get(path: str, **kwargs: object) -> httpx.Response:
                call_log.append(f"GET {path}")
                req = httpx.Request("GET", f"https://paper-api.alpaca.markets/v2{path}")
                if path == "/orders":
                    return httpx.Response(200, json=[{"id": "leg_sl_1"}, {"id": "leg_tp_2"}], request=req)
                return httpx.Response(200, json={"status": "filled", "filled_avg_price": "505.50"}, request=req)

            async def fake_delete(path: str, **kwargs: object) -> httpx.Response:
                call_log.append(f"DELETE {path}")
                req = httpx.Request("DELETE", f"https://paper-api.alpaca.markets/v2{path}")
                if path == "/positions/SPY":
                    return httpx.Response(200, json={"id": "close_ord_1"}, request=req)
                return httpx.Response(204, request=req)

            ab._client.get = fake_get  # type: ignore[method-assign]
            ab._client.delete = fake_delete  # type: ignore[method-assign]

            closed = await ab.close_position("pos_spy_1", 505.0, "test_trail")
            self.assertEqual(closed.status, PositionStatus.CLOSED)
            self.assertEqual(
                call_log[:4],
                ["GET /orders", "DELETE /orders/leg_sl_1", "DELETE /orders/leg_tp_2", "DELETE /positions/SPY"],
            )
            await ab.close()
            await db.close()

    def test_skfolio_hrp_and_macro_snapshot(self) -> None:
        import numpy as np
        import pandas as pd
        from adapters.macro_plugin import MacroSnapshot
        from core.portfolio_optimizer import compute_hrp_weights_from_returns

        rng = np.random.default_rng(42)
        returns = pd.DataFrame(
            {
                "SPY": rng.normal(0.0005, 0.008, 60),
                "QQQ": rng.normal(0.0006, 0.011, 60),
                "TSLA": rng.normal(0.0010, 0.045, 60),
                "BTC/USDT": rng.normal(0.0010, 0.035, 60),
            }
        )
        weights = compute_hrp_weights_from_returns(returns)
        self.assertEqual(set(weights.keys()), {"SPY", "QQQ", "TSLA", "BTC/USDT"})
        self.assertAlmostEqual(sum(weights.values()), 1.0, places=2)
        # HRP must allocate strictly more weight to low-volatility SPY than high-volatility TSLA
        self.assertGreater(weights["SPY"], weights["TSLA"])

        snap = MacroSnapshot(source="FRED", vix=27.4, us10y_yield=4.35, fed_funds_rate=4.50)
        self.assertEqual(snap.regime_label, "RISK_OFF (High Volatility)")
        line = snap.to_prompt_line()
        self.assertIn("VIX=27.40", line)
        self.assertIn("US10Y=4.35%", line)

    def test_quant_strategies_bb_rsi2_and_pullback(self) -> None:
        from adapters.cex_plugin import CexMarketSnapshot
        from agents.quant_strategies import evaluate_quant_signal

        # 1. US Stock 1D_RSI2_CONNORS: macro uptrend (100 -> 130) followed by sharp 2-day washout (130 -> 121 -> 118)
        daily_bars = tuple(
            (100.0 + i * 0.2, 101.0 + i * 0.2, 99.0 + i * 0.2, 100.0 + i * 0.2)
            for i in range(160)
        ) + (
            (131.0, 131.5, 124.0, 125.0),
            (125.0, 125.2, 120.5, 121.0),
        )
        nvda_snap = CexMarketSnapshot(
            exchange="alpaca-stock",
            symbol="NVDA",
            price=121.0,
            change_15m_pct=-0.5,
            change_24h_pct=-4.0,
            ema20=123.0,
            ema50=126.0,
            rsi14=32.0,
            volume_ratio=1.4,
            min_notional_usd=10.0,
            bars_1d=daily_bars,
        )
        sig_rsi2 = evaluate_quant_signal(nvda_snap)
        self.assertTrue(sig_rsi2.triggered)
        self.assertEqual(sig_rsi2.strategy_id, "1D_RSI2_CONNORS")
        self.assertLess(sig_rsi2.stop_loss, 121.0)
        self.assertGreater(sig_rsi2.take_profit, 121.0)

        # Bear market protection: if price is below 1D EMA200, RSI(2) < 15 must NOT catch falling knife
        bear_bars = tuple(
            (150.0 - i * 0.3, 151.0 - i * 0.3, 149.0 - i * 0.3, 150.0 - i * 0.3)
            for i in range(160)
        ) + ((102.0, 102.0, 95.0, 96.0),)
        bear_snap = CexMarketSnapshot(
            exchange="alpaca-stock",
            symbol="NVDA",
            price=96.0,
            change_15m_pct=-1.0,
            change_24h_pct=-5.0,
            ema20=99.0,
            ema50=103.0,
            rsi14=25.0,
            volume_ratio=1.5,
            min_notional_usd=10.0,
            bars_1d=bear_bars,
        )
        self.assertFalse(evaluate_quant_signal(bear_snap).triggered)

        # 2. Crypto 4H_BB_REVERSION: steady base around 2000, prior bar pierces 4H BB lower band (1910), current bounces to 1960
        crypto_4h = tuple(
            (2000.0 + (i % 5) * 4.0, 2015.0, 1990.0, 2002.0 + (i % 4) * 3.0)
            for i in range(140)
        ) + (
            (2000.0, 2002.0, 1965.0, 1970.0),
            (1970.0, 1972.0, 1905.0, 1915.0),
            (1915.0, 1965.0, 1912.0, 1960.0),
        )
        eth_snap = CexMarketSnapshot(
            exchange="binanceus",
            symbol="ETH/USDT",
            price=1960.0,
            change_15m_pct=0.8,
            change_24h_pct=-2.0,
            ema20=1955.0,
            ema50=1980.0,
            rsi14=44.0,
            volume_ratio=1.3,
            min_notional_usd=10.0,
            bars_4h=crypto_4h,
        )
        sig_bb = evaluate_quant_signal(eth_snap)
        self.assertTrue(sig_bb.triggered)
        self.assertEqual(sig_bb.strategy_id, "4H_BB_REVERSION")
        self.assertLess(sig_bb.stop_loss, 1960.0)
        self.assertGreater(sig_bb.take_profit, 1960.0)


if __name__ == "__main__":
    unittest.main()
