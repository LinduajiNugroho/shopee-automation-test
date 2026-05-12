"""Small helpers: jitter, human-ish mouse moves, timing."""

from __future__ import annotations

import asyncio
import random
import time
from collections.abc import Awaitable, Callable
from typing import TypeVar

from playwright.async_api import Page

T = TypeVar("T")


async def sleep_jitter_ms(base_ms: int, spread_ms: int = 50) -> None:
    """Short non-blocking delay with small randomization (anti-rhythm)."""
    low = max(0, base_ms - spread_ms)
    high = base_ms + spread_ms
    await asyncio.sleep(random.uniform(low, high) / 1000.0)


async def humanish_mouse_wiggle(page: Page, moves: int = 2) -> None:
    """Optional subtle pointer moves; keep minimal for speed."""
    try:
        vp = page.viewport_size or {"width": 1280, "height": 720}
        w, h = int(vp["width"]), int(vp["height"])
        for _ in range(moves):
            x = random.randint(int(w * 0.2), int(w * 0.8))
            y = random.randint(int(h * 0.2), int(h * 0.8))
            await page.mouse.move(x, y, steps=random.randint(3, 8))
            await asyncio.sleep(random.uniform(0.01, 0.04))
    except Exception:
        return


class LatencyBenchmark:
    """Simple wall-clock benchmark for critical sections."""

    def __init__(self, label: str) -> None:
        self.label = label
        self._t0 = time.perf_counter()

    def elapsed_ms(self) -> float:
        return (time.perf_counter() - self._t0) * 1000.0

    def __str__(self) -> str:
        return f"{self.label}: {self.elapsed_ms():.2f}ms"


async def retry_async(
    fn: Callable[[], Awaitable[T]],
    *,
    attempts: int,
    backoff_base_sec: float,
    log,
    label: str,
) -> T:
    last_exc: Exception | None = None
    for i in range(attempts):
        try:
            return await fn()
        except Exception as exc:  # noqa: BLE001 — resilience by design
            last_exc = exc
            log.warning("%s attempt %s/%s failed: %s", label, i + 1, attempts, exc)
            if i < attempts - 1:
                await asyncio.sleep(backoff_base_sec * (2**i))
    assert last_exc is not None
    raise last_exc
