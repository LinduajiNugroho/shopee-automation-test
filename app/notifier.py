"""Telegram notifications via Bot API (aiohttp)."""

from __future__ import annotations

import logging
from typing import Any

import aiohttp

log = logging.getLogger(__name__)


class TelegramNotifier:
    def __init__(self, bot_token: str, chat_id: str) -> None:
        self.bot_token = (bot_token or "").strip()
        self.chat_id = (chat_id or "").strip()
        self._enabled = bool(self.bot_token and self.chat_id)

    @property
    def enabled(self) -> bool:
        return self._enabled

    async def send(self, text: str, *, silent: bool = False) -> bool:
        if not self._enabled:
            log.debug("Telegram disabled; skip: %s", text[:120])
            return False
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        payload: dict[str, Any] = {
            "chat_id": self.chat_id,
            "text": text[:4000],
            "disable_web_page_preview": True,
        }
        if silent:
            payload["disable_notification"] = True
        try:
            timeout = aiohttp.ClientTimeout(total=15)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(url, json=payload) as resp:
                    if resp.status != 200:
                        body = await resp.text()
                        log.error("Telegram HTTP %s: %s", resp.status, body[:500])
                        return False
            return True
        except Exception as exc:  # noqa: BLE001
            log.error("Telegram send failed: %s", exc)
            return False
