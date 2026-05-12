"""DOM helpers: fallback selectors, visibility, safe clicks."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from playwright.async_api import Locator, Page

from app.selectors import SelectorBundle

if TYPE_CHECKING:
    pass

log = logging.getLogger(__name__)


async def locator_visible(locator: Locator, timeout_ms: int = 800) -> bool:
    try:
        await locator.wait_for(state="visible", timeout=timeout_ms)
        return await locator.is_enabled()
    except Exception:
        return False


async def click_selector_bundle(
    page: Page,
    bundle: SelectorBundle,
    *,
    timeout_ms: int = 2500,
    force: bool = False,
) -> bool:
    """Try CSS locators first, then get_by_text partial matches."""
    for css in bundle.css:
        loc = page.locator(css).first
        try:
            if await loc.count() == 0:
                continue
            await loc.click(timeout=timeout_ms, force=force)
            return True
        except Exception as exc:  # noqa: BLE001
            log.debug("click miss css=%s err=%s", css, exc)
            continue
    for text in bundle.text_contains:
        try:
            loc = page.get_by_text(text, exact=False).first
            if await loc.count() == 0:
                continue
            await loc.click(timeout=timeout_ms, force=force)
            return True
        except Exception as exc:  # noqa: BLE001
            log.debug("click miss text=%s err=%s", text, exc)
            continue
    return False


async def page_has_sensitive_payment(page: Page) -> bool:
    from app.selectors import PAYMENT_SENSITIVE

    for css in PAYMENT_SENSITIVE.css:
        loc = page.locator(css).first
        try:
            if await loc.count() and await loc.is_visible():
                return True
        except Exception:
            continue
    return False


async def dismiss_popups(page: Page) -> None:
    from app.selectors import POPUP_CLOSE

    await click_selector_bundle(page, POPUP_CLOSE, timeout_ms=800, force=True)
