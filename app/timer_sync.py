"""NTP time sync and high-resolution sleep until target (T + offset_ms)."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone
from typing import Callable

import ntplib

log = logging.getLogger(__name__)


def sync_ntp_offset_seconds(server: str, timeout_sec: float = 5.0) -> float:
    """
    Return offset such that: true_utc ≈ time.time() + offset.
    Positive offset means system clock is behind NTP.
    """
    client = ntplib.NTPClient()
    response = client.request(server, version=3, timeout=timeout_sec)
    # tx_time is server time when request left server; dest_time is local receive time
    offset = response.offset
    log.info("NTP %s offset=%.4fs delay=%.4fs", server, offset, response.delay)
    return float(offset)


async def get_ntp_offset_async(server: str, timeout_sec: float) -> float:
    return await asyncio.to_thread(sync_ntp_offset_seconds, server, timeout_sec)


def monotonic_at_utc(ntp_offset: float) -> float:
    """Approximate current UTC epoch using monotonic anchor + NTP offset."""
    # We use time.time() corrected by ntp offset from a fresh sync.
    return time.time() + ntp_offset


def parse_flash_sale_instant(iso_string: str) -> datetime:
    """Parse ISO datetime; assume UTC if no tz."""
    s = iso_string.strip()
    if not s:
        raise ValueError("FLASH_SALE_DATETIME is empty")
    # Python 3.11+ fromisoformat handles 'Z' in some versions — normalize
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


async def sleep_until_utc(
    target_utc: datetime,
    *,
    ntp_offset: float,
    wake_before_ms: int,
    should_abort: Callable[[], bool] | None = None,
    tick_ms: int = 25,
) -> None:
    """
    Busy-wait friendly: asyncio sleep in small slices until (target + wake_before_ms).

    wake_before_ms negative => e.g. -100 means fire 100ms BEFORE target.
    """
    target_ts = target_utc.timestamp()
    fire_at = target_ts + (wake_before_ms / 1000.0)

    while True:
        if should_abort and should_abort():
            raise asyncio.CancelledError()
        now = monotonic_at_utc(ntp_offset)
        remaining = fire_at - now
        if remaining <= 0:
            return
        # Last 200ms spin tighter
        if remaining > 0.2:
            await asyncio.sleep(min(remaining * 0.5, tick_ms / 1000.0))
        else:
            await asyncio.sleep(min(remaining, 0.002))
