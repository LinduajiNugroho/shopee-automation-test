"""Playwright browser factory: stealth-ish Chromium, resource blocking, storage state."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from playwright.async_api import Browser, BrowserContext, Page, Playwright, async_playwright

from app.config import AppConfig

log = logging.getLogger(__name__)

CHROMIUM_ARGS: list[str] = [
    "--disable-blink-features=AutomationControlled",
    "--disable-dev-shm-usage",
    "--no-sandbox",
    "--disable-setuid-sandbox",
    "--disable-infobars",
    "--window-size=1365,900",
    "--disable-extensions",
    "--disable-component-extensions-with-background-pages",
    "--disable-default-apps",
    "--mute-audio",
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-backgrounding-occluded-windows",
    "--disable-background-timer-throttling",
    "--disable-renderer-backgrounding",
    "--disable-features=TranslateUI",
    "--disable-ipc-flooding-protection",
]

STEALTH_INIT_SCRIPT = """
Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
Object.defineProperty(navigator, 'languages', { get: () => ['id-ID', 'id', 'en-US', 'en'] });
"""


def _realistic_headers(cfg: AppConfig) -> dict[str, str]:
    return {
        "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7",
        "sec-ch-ua": '"Chromium";v="122", "Not(A:Brand";v="24", "Google Chrome";v="122"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
    }


async def _route_block_resources(route, cfg: AppConfig) -> None:
    rtype = route.request.resource_type
    try:
        if cfg.block_images and rtype == "image":
            await route.abort()
            return
        if cfg.block_fonts and rtype == "font":
            await route.abort()
            return
        await route.continue_()
    except Exception:
        try:
            await route.continue_()
        except Exception:
            pass


class BrowserManager:
    """Lifecycle wrapper for Playwright browser/context."""

    def __init__(self, cfg: AppConfig) -> None:
        self.cfg = cfg
        self._pw: Playwright | None = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None

    async def __aenter__(self) -> BrowserManager:
        await self.start()
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.close()

    @property
    def context(self) -> BrowserContext:
        if self._context is None:
            raise RuntimeError("Browser not started")
        return self._context

    async def start(self, *, headed: bool = False) -> None:
        self._pw = await async_playwright().start()
        args = list(CHROMIUM_ARGS)
        if self.cfg.low_memory_mode:
            args.extend(
                [
                    "--disable-background-networking",
                    "--js-flags=--max-old-space-size=256",
                    "--disable-gpu",
                    "--disable-software-rasterizer",
                ]
            )

        self._browser = await self._pw.chromium.launch(
            headless=not headed and self.cfg.headless,
            slow_mo=self.cfg.slow_mo_ms,
            channel=None,
            args=args,
        )

        storage: Path = self.cfg.storage_state_path
        storage_kw: dict[str, Any] = {}
        if storage.exists() and storage.stat().st_size > 10:
            storage_kw["storage_state"] = str(storage)

        self._context = await self._browser.new_context(
            viewport={"width": 1365, "height": 900},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
            ),
            locale="id-ID",
            timezone_id="Asia/Jakarta",
            extra_http_headers=_realistic_headers(self.cfg),
            ignore_https_errors=False,
            **storage_kw,
        )
        await self._context.add_init_script(STEALTH_INIT_SCRIPT)
        await self._context.route("**/*", lambda route: _route_block_resources(route, self.cfg))

    async def new_page(self) -> Page:
        page = await self.context.new_page()
        page.set_default_timeout(self.cfg.default_timeout_ms)
        page.set_default_navigation_timeout(self.cfg.navigation_timeout_ms)
        return page

    async def save_storage_state(self) -> None:
        path = self.cfg.storage_state_path
        path.parent.mkdir(parents=True, exist_ok=True)
        await self.context.storage_state(path=str(path))
        log.info("Saved storage state to %s", path)

    async def close(self) -> None:
        if self._context:
            await self._context.close()
            self._context = None
        if self._browser:
            await self._browser.close()
            self._browser = None
        if self._pw:
            await self._pw.stop()
            self._pw = None
