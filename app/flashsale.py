"""Flash sale timing, product preload, fast Buy Now."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time

from playwright.async_api import Page

from app.config import AppConfig
from app.dom import click_selector_bundle, dismiss_popups
from app.login import detect_login_wall
from app.notifier import TelegramNotifier
from app.selectors import BUY_NOW_BUTTON
from app.timer_sync import get_ntp_offset_async, monotonic_at_utc, parse_flash_sale_instant, sleep_until_utc
from app.utils import LatencyBenchmark, humanish_mouse_wiggle, retry_async, sleep_jitter_ms

log = logging.getLogger(__name__)


async def select_variations(page: Page, v1: str, v2: str) -> None:
    """Click variation chips matching configured labels (substring match)."""
    for label in (v1, v2):
        lab = (label or "").strip()
        if not lab:
            continue
        try:
            btn = page.get_by_role("button", name=lab, exact=False).first
            if await btn.count():
                await btn.click(timeout=4000)
                await sleep_jitter_ms(35)
                continue
        except Exception:
            pass
        try:
            loc = page.locator("button").filter(has_text=lab).first
            if await loc.count():
                await loc.click(timeout=4000)
                await sleep_jitter_ms(35)
        except Exception as exc:  # noqa: BLE001
            log.warning("Variation click failed for %r: %s", lab, exc)


async def preload_product_page(page: Page, url: str) -> None:
    await page.goto(url, wait_until="domcontentloaded")
    await dismiss_popups(page)


async def ensure_buy_ready(page: Page) -> None:
    """Warm DOM; shorten CSS animations for snappier UI."""
    try:
        await page.evaluate(
            """() => {
              const style = document.createElement('style');
              style.textContent = `* { animation-duration: 0.001ms !important; animation-iteration-count: 1 !important; transition-duration: 0.001ms !important; }`;
              document.documentElement.appendChild(style);
            }"""
        )
    except Exception:
        pass


async def ping_shopee_latency_ms(base_url: str) -> float | None:
    import aiohttp

    url = base_url.rstrip("/") + "/"
    t0 = time.perf_counter()
    try:
        timeout = aiohttp.ClientTimeout(total=8)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.head(url, allow_redirects=True) as resp:
                _ = resp.status
        return (time.perf_counter() - t0) * 1000.0
    except Exception:
        return None


async def wait_for_flash_trigger(
    cfg: AppConfig,
    *,
    notifier: TelegramNotifier,
    cancel_event: asyncio.Event | None = None,
) -> float:
    """NTP sync + sleep until trigger; returns ntp_offset used."""
    if not cfg.flash_sale_datetime_utc.strip():
        raise ValueError("FLASH_SALE_DATETIME is required for timed run.")
    target = parse_flash_sale_instant(cfg.flash_sale_datetime_utc)
    ntp_off = await get_ntp_offset_async(cfg.ntp_server, cfg.ntp_sync_timeout_sec)
    await notifier.send(f"⏱ Flash sale armed for UTC {target.isoformat()} (offset {cfg.trigger_offset_ms} ms).")

    def abort() -> bool:
        return cancel_event.is_set() if cancel_event else False

    await sleep_until_utc(
        target,
        ntp_offset=ntp_off,
        wake_before_ms=cfg.trigger_offset_ms,
        should_abort=abort if cancel_event else None,
        tick_ms=20,
    )
    return ntp_off


async def click_buy_now_fast(page: Page, cfg: AppConfig) -> bool:
    bench = LatencyBenchmark("buy_now_click")
    ok = await click_selector_bundle(page, BUY_NOW_BUTTON, timeout_ms=2500, force=True)
    log.info(str(bench))
    return ok


async def _click_buy_once(page: Page, cfg: AppConfig) -> bool:
    if not await click_buy_now_fast(page, cfg):
        raise RuntimeError("Buy Now not clicked")
    return True


async def run_product_flash_window(
    page: Page,
    cfg: AppConfig,
    product: dict[str, str],
    notifier: TelegramNotifier,
    *,
    ntp_offset: float,
    cancel_event: asyncio.Event | None = None,
) -> tuple[bool, str]:
    """
    Preload page, optional preload wait, fire Buy Now at T + TRIGGER_OFFSET_MS.
    Returns (success, detail).
    """
    url = product["url"]
    await preload_product_page(page, url)
    if await detect_login_wall(page):
        return False, "Session expired or login required."
    await select_variations(page, product.get("variation_1", ""), product.get("variation_2", ""))
    await ensure_buy_ready(page)
    await notifier.send("🛒 Product page preloaded; monitoring time.")

    if not cfg.flash_sale_datetime_utc.strip():
        await humanish_mouse_wiggle(page, moves=1)
        ok = await click_buy_now_fast(page, cfg)
        return (ok, "immediate" if ok else "buy_now_miss")

    target = parse_flash_sale_instant(cfg.flash_sale_datetime_utc)
    preload_at = target.timestamp() - cfg.preload_seconds_before
    now = monotonic_at_utc(ntp_offset)

    if preload_at > now:

        async def ping_loop() -> None:
            if cfg.ping_shopee_interval_sec <= 0:
                return
            while True:
                ms = await ping_shopee_latency_ms(cfg.shopee_base_url)
                if ms is not None:
                    log.info("Ping Shopee ~%.1fms", ms)
                await asyncio.sleep(cfg.ping_shopee_interval_sec)

        ping_task = asyncio.create_task(ping_loop())
        try:

            async def wait_preload() -> None:
                while monotonic_at_utc(ntp_offset) < preload_at:
                    if cancel_event and cancel_event.is_set():
                        raise asyncio.CancelledError()
                    await asyncio.sleep(0.2)

            await wait_preload()
        finally:
            ping_task.cancel()
            with contextlib.suppress(Exception):
                await ping_task

    await sleep_until_utc(
        parse_flash_sale_instant(cfg.flash_sale_datetime_utc),
        ntp_offset=ntp_offset,
        wake_before_ms=cfg.trigger_offset_ms,
        should_abort=(lambda: cancel_event.is_set()) if cancel_event else None,
        tick_ms=15,
    )

    await notifier.send("⚡ Flash sale trigger — clicking Beli Sekarang.")

    async def buy_attempt() -> bool:
        return await _click_buy_once(page, cfg)

    try:
        ok = await retry_async(
            buy_attempt,
            attempts=3,
            backoff_base_sec=0.08,
            log=log,
            label="buy_now",
        )
        return (bool(ok), "buy_ok" if ok else "buy_retry_exhausted")
    except Exception as exc:  # noqa: BLE001
        return (False, str(exc))
