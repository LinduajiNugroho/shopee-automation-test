"""Session login: first-time manual login, storage state, session health."""

from __future__ import annotations

import asyncio
import logging

from playwright.async_api import Page

from app.browser import BrowserManager
from app.config import AppConfig
from app.selectors import LOGGED_IN_HINTS

log = logging.getLogger(__name__)


async def is_logged_in(page: Page) -> bool:
    """Heuristic: logged-in hints present and login CTA not dominant."""
    try:
        for css in LOGGED_IN_HINTS.css:
            loc = page.locator(css).first
            if await loc.count() and await loc.is_visible():
                return True
    except Exception:
        pass
    return False


async def detect_login_wall(page: Page) -> bool:
    """Heuristic: Shopee is asking for login (session expired or cold start)."""
    url = (page.url or "").lower()
    if "login" in url:
        return True
    try:
        if await page.get_by_text("Masuk", exact=True).first.is_visible():
            return True
        if await page.get_by_text("Log in", exact=False).first.is_visible():
            return True
    except Exception:
        pass
    return False


async def wait_manual_login(page: Page, *, idle_sec: int = 900) -> bool:
    """Poll until logged in or idle timeout."""
    import time as _time

    deadline = _time.monotonic() + idle_sec
    while _time.monotonic() < deadline:
        if await is_logged_in(page):
            return True
        await asyncio.sleep(1.5)
    return False


async def run_interactive_login(cfg: AppConfig) -> None:
    """
    First-time login: headed browser, user completes Shopee login, we persist storage.
    On VPS use Xvfb or SSH -X; README documents this.
    """
    from app.logger import setup_logging

    setup_logging(cfg.logs_dir, cfg.log_level)
    log.info("Starting interactive login (headed). Complete login in the browser window.")

    mgr = BrowserManager(cfg)
    await mgr.start(headed=True)
    page = await mgr.new_page()
    try:
        login_url = f"{cfg.shopee_base_url}/buyer/login"
        await page.goto(login_url, wait_until="domcontentloaded")
        ok = await wait_manual_login(page, idle_sec=1200)
        if not ok:
            raise RuntimeError("Login not detected within timeout.")
        await mgr.save_storage_state()
        log.info("Login session saved to %s", cfg.storage_state_path)
    finally:
        await mgr.close()


async def verify_session(cfg: AppConfig) -> bool:
    """Open base URL and check session still valid."""
    mgr = BrowserManager(cfg)
    await mgr.start(headed=False)
    page = await mgr.new_page()
    try:
        await page.goto(cfg.shopee_base_url, wait_until="domcontentloaded")
        await asyncio.sleep(2)
        return await is_logged_in(page)
    finally:
        await mgr.close()
