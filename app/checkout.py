"""Checkout after Buy Now: shipping, voucher, stop before OTP/PIN."""

from __future__ import annotations

import logging
import time
from pathlib import Path

from playwright.async_api import Page

from app.config import AppConfig
from app.dom import click_selector_bundle, dismiss_popups, page_has_sensitive_payment
from app.selectors import CHECKOUT_BUTTON, PLACE_ORDER, SHIPPING_ROW, VOUCHER_APPLY, VOUCHER_INPUT
from app.utils import retry_async, sleep_jitter_ms

log = logging.getLogger(__name__)


async def screenshot_fail(page: Page, shots_dir: Path, tag: str) -> Path:
    shots_dir.mkdir(parents=True, exist_ok=True)
    name = shots_dir / f"fail_{int(time.time())}_{tag}.png"
    try:
        await page.screenshot(path=str(name), full_page=True)
    except Exception as exc:  # noqa: BLE001
        log.error("screenshot failed: %s", exc)
        return shots_dir / "screenshot_failed.txt"
    return name


async def try_apply_voucher(page: Page, code: str) -> None:
    if not code.strip():
        return
    try:
        for css in VOUCHER_INPUT.css:
            inp = page.locator(css).first
            if await inp.count():
                await inp.fill(code.strip(), timeout=3000)
                await sleep_jitter_ms(40)
                await click_selector_bundle(page, VOUCHER_APPLY, timeout_ms=4000)
                return
    except Exception as exc:  # noqa: BLE001
        log.warning("Voucher apply skipped/failed: %s", exc)


async def pick_default_shipping(page: Page) -> None:
    """Click first visible shipping option if multiple."""
    for css in SHIPPING_ROW.css:
        try:
            row = page.locator(css).first
            if await row.count() and await row.is_visible():
                await row.click(timeout=3000)
                return
        except Exception:
            continue


async def run_checkout_flow(page: Page, cfg: AppConfig) -> tuple[bool, str]:
    """
    Returns (success, message). Stops before OTP/PIN entry; user completes payment manually.
    """
    await dismiss_popups(page)
    await sleep_jitter_ms(25)

    async def step_checkout() -> None:
        ok = await click_selector_bundle(page, CHECKOUT_BUTTON, timeout_ms=5000)
        if not ok:
            raise RuntimeError("Checkout button not found")

    await retry_async(
        step_checkout,
        attempts=max(1, cfg.max_checkout_retries),
        backoff_base_sec=cfg.retry_backoff_base_sec,
        log=log,
        label="checkout_click",
    )

    await dismiss_popups(page)
    await pick_default_shipping(page)
    await try_apply_voucher(page, cfg.voucher_code)

    if await page_has_sensitive_payment(page):
        return True, "Stopped at payment/OTP step as configured."

    ok_place = await click_selector_bundle(page, PLACE_ORDER, timeout_ms=8000)
    if not ok_place:
        log.warning("Place order / pay button not found; may already be at payment.")

    await sleep_jitter_ms(60)
    if await page_has_sensitive_payment(page):
        return True, "Reached OTP/PIN/payment screen — manual action required."

    return True, "Checkout flow advanced; verify payment screen manually if needed."
