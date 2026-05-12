"""Load configuration from environment (.env). No secrets in code."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from dotenv import load_dotenv


def _bool(v: str | None, default: bool = False) -> bool:
    if v is None:
        return default
    return v.strip().lower() in {"1", "true", "yes", "on"}


def _int(v: str | None, default: int) -> int:
    try:
        return int(v) if v is not None and str(v).strip() != "" else default
    except ValueError:
        return default


def _float(v: str | None, default: float) -> float:
    try:
        return float(v) if v is not None and str(v).strip() != "" else default
    except ValueError:
        return default


@dataclass
class AppConfig:
    """Runtime configuration loaded once at startup."""

    # Paths (resolved from project root)
    project_root: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent)
    cookies_dir: Path = field(init=False)
    logs_dir: Path = field(init=False)
    screenshots_dir: Path = field(init=False)
    storage_state_path: Path = field(init=False)

    # Browser
    headless: bool = True
    slow_mo_ms: int = 0
    shopee_base_url: str = "https://shopee.co.id"
    navigation_timeout_ms: int = 60_000
    default_timeout_ms: int = 15_000
    block_images: bool = True
    block_fonts: bool = True
    low_memory_mode: bool = True

    # Product / flash sale
    product_url: str = ""
    variation_1: str = ""
    variation_2: str = ""
    product_queue_json: str = "[]"  # optional multi-product: [{"url","v1","v2"}]

    # Timing (NTP + trigger offset)
    ntp_server: str = "pool.ntp.org"
    ntp_sync_timeout_sec: float = 5.0
    flash_sale_datetime_utc: str = ""  # ISO 8601 e.g. 2026-05-12T10:00:00+07:00 or with Z
    trigger_offset_ms: int = -100  # T - 100ms default
    preload_seconds_before: int = 120

    # Checkout
    voucher_code: str = ""
    max_checkout_retries: int = 3
    retry_backoff_base_sec: float = 0.5

    # Telegram
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    # Logging
    log_level: str = "INFO"

    # Monitoring / benchmark
    ping_shopee_interval_sec: int = 0  # 0 = disabled during wait

    @classmethod
    def from_env(cls, env_path: Path | None = None) -> AppConfig:
        if env_path:
            load_dotenv(env_path)
        else:
            load_dotenv()

        root = Path(__file__).resolve().parent.parent
        cfg = cls(project_root=root)
        cfg.cookies_dir = root / "cookies"
        cfg.logs_dir = root / "logs"
        cfg.screenshots_dir = root / "screenshots"
        cfg.storage_state_path = cfg.cookies_dir / "storage_state.json"

        cfg.headless = _bool(os.getenv("HEADLESS"), True)
        cfg.slow_mo_ms = _int(os.getenv("SLOW_MO_MS"), 0)
        cfg.shopee_base_url = (os.getenv("SHOPEE_BASE_URL") or "https://shopee.co.id").rstrip("/")
        cfg.navigation_timeout_ms = _int(os.getenv("NAVIGATION_TIMEOUT_MS"), 60_000)
        cfg.default_timeout_ms = _int(os.getenv("DEFAULT_TIMEOUT_MS"), 15_000)
        cfg.block_images = _bool(os.getenv("BLOCK_IMAGES"), True)
        cfg.block_fonts = _bool(os.getenv("BLOCK_FONTS"), True)
        cfg.low_memory_mode = _bool(os.getenv("LOW_MEMORY_MODE"), True)

        cfg.product_url = os.getenv("PRODUCT_URL") or ""
        cfg.variation_1 = os.getenv("VARIATION_1") or ""
        cfg.variation_2 = os.getenv("VARIATION_2") or ""
        cfg.product_queue_json = os.getenv("PRODUCT_QUEUE_JSON") or "[]"

        cfg.ntp_server = os.getenv("NTP_SERVER") or "pool.ntp.org"
        cfg.ntp_sync_timeout_sec = _float(os.getenv("NTP_SYNC_TIMEOUT_SEC"), 5.0)
        cfg.flash_sale_datetime_utc = os.getenv("FLASH_SALE_DATETIME") or ""
        cfg.trigger_offset_ms = _int(os.getenv("TRIGGER_OFFSET_MS"), -100)
        cfg.preload_seconds_before = _int(os.getenv("PRELOAD_SECONDS_BEFORE"), 120)

        cfg.voucher_code = os.getenv("VOUCHER_CODE") or ""
        cfg.max_checkout_retries = _int(os.getenv("MAX_CHECKOUT_RETRIES"), 3)
        cfg.retry_backoff_base_sec = _float(os.getenv("RETRY_BACKOFF_BASE_SEC"), 0.5)

        cfg.telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN") or ""
        cfg.telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID") or ""

        cfg.log_level = os.getenv("LOG_LEVEL") or "INFO"
        cfg.ping_shopee_interval_sec = _int(os.getenv("PING_SHOPEE_INTERVAL_SEC"), 0)

        cfg.cookies_dir.mkdir(parents=True, exist_ok=True)
        cfg.logs_dir.mkdir(parents=True, exist_ok=True)
        cfg.screenshots_dir.mkdir(parents=True, exist_ok=True)

        return cfg

    def product_queue(self) -> list[dict[str, Any]]:
        raw = self.product_queue_json.strip()
        if not raw:
            return []
        try:
            data = json.loads(raw)
            if isinstance(data, list):
                return data
        except json.JSONDecodeError:
            pass
        return []

    def resolved_products(self) -> list[dict[str, str]]:
        """Single PRODUCT_URL or multi PRODUCT_QUEUE_JSON; normalized keys."""
        items: list[dict[str, str]] = []
        q = self.product_queue()
        if q:
            for entry in q:
                if not isinstance(entry, dict):
                    continue
                url = str(entry.get("url") or entry.get("PRODUCT_URL") or "").strip()
                if not url:
                    continue
                items.append(
                    {
                        "url": url,
                        "variation_1": str(entry.get("variation_1") or entry.get("VARIATION_1") or "").strip(),
                        "variation_2": str(entry.get("variation_2") or entry.get("VARIATION_2") or "").strip(),
                    }
                )
            return items
        if self.product_url.strip():
            items.append(
                {
                    "url": self.product_url.strip(),
                    "variation_1": self.variation_1.strip(),
                    "variation_2": self.variation_2.strip(),
                }
            )
        return items
