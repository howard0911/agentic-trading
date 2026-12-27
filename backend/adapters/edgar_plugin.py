"""Free SEC EDGAR fundamental & insider-trading (Form 4 / 8-K / 10-Q) adapter via edgartools."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# Index & inverse ETFs do not file corporate Form 4 insider / 10-Q reports
ETF_SKIP_SET: frozenset[str] = frozenset({"SPY", "QQQ", "BITI", "SH", "SQQQ", "IWM", "DIA", "VOO"})
CACHE_TTL_SEC = 6 * 3600.0


@dataclass(frozen=True)
class SecFilingIntel:
    """Concise SEC EDGAR filing summary for a US public company."""

    ticker: str
    company_name: str
    recent_form4_count: int
    latest_form4_date: str | None
    recent_material_filings: tuple[str, ...]

    def to_prompt_line(self) -> str:
        """Render a compact 1-2 line SEC intelligence summary for LLM analysts."""
        parts = [f"SEC EDGAR ({self.company_name}):"]
        if self.recent_form4_count > 0:
            date_note = f", latest {self.latest_form4_date}" if self.latest_form4_date else ""
            parts.append(f"Form 4 insider filings in last 10 reports: {self.recent_form4_count}{date_note}")
        else:
            parts.append("No recent Form 4 insider filings")
        if self.recent_material_filings:
            parts.append("Recent 8-K/10-Q/10-K: " + "; ".join(self.recent_material_filings[:3]))
        return " | ".join(parts)


class EdgarIntelPlugin:
    """Async cached SEC EDGAR reader powered by edgartools ($0, requires SEC User-Agent identity)."""

    def __init__(self, identity: str = "") -> None:
        self._identity = identity.strip() or "AgenticTradingDesk research@agentic-trading.local"
        self._cache: dict[str, tuple[float, SecFilingIntel | None]] = {}
        self._identity_configured = False

    def _fetch_sync(self, ticker: str) -> SecFilingIntel | None:
        from edgar import Company, set_identity

        if not self._identity_configured:
            set_identity(self._identity)
            self._identity_configured = True

        company = Company(ticker)
        company_name = str(getattr(company, "name", ticker) or ticker)

        form4_count = 0
        latest_form4_date: str | None = None
        try:
            f4 = company.get_filings(form="4").latest(10)
            if f4 is not None:
                items = list(f4) if hasattr(f4, "__iter__") else [f4]
                form4_count = len(items)
                if items:
                    latest_form4_date = str(getattr(items[0], "filing_date", "") or "") or None
        except Exception as exc:
            logger.debug("SEC Form 4 lookup skipped", extra={"ticker": ticker, "error": str(exc)})

        material: list[str] = []
        try:
            filings = company.get_filings(form=["8-K", "10-Q", "10-K"]).latest(5)
            if filings is not None:
                items = list(filings) if hasattr(filings, "__iter__") else [filings]
                for item in items[:3]:
                    form_type = str(getattr(item, "form", "") or "")
                    fdate = str(getattr(item, "filing_date", "") or "")
                    if form_type and fdate:
                        material.append(f"{form_type} ({fdate})")
        except Exception as exc:
            logger.debug("SEC 8-K/10-Q lookup skipped", extra={"ticker": ticker, "error": str(exc)})

        return SecFilingIntel(
            ticker=ticker,
            company_name=company_name,
            recent_form4_count=form4_count,
            latest_form4_date=latest_form4_date,
            recent_material_filings=tuple(material),
        )

    async def fetch_company_intel(self, ticker: str) -> SecFilingIntel | None:
        """Fetch SEC Form 4 & 8-K/10-Q/10-K summary with a 6-hour cache (skips ETFs)."""
        sym = ticker.strip().upper()
        if not sym or sym in ETF_SKIP_SET or "/" in sym or sym.startswith("PM-"):
            return None

        now = time.monotonic()
        cached = self._cache.get(sym)
        if cached is not None and (now - cached[0]) < CACHE_TTL_SEC:
            return cached[1]

        try:
            intel = await asyncio.to_thread(self._fetch_sync, sym)
            self._cache[sym] = (now, intel)
            return intel
        except Exception as exc:
            logger.debug("SEC EDGAR lookup skipped", extra={"ticker": sym, "error": str(exc)})
            self._cache[sym] = (now, None)
            return None
