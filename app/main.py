"""
CLI entry: --login | --run | --test

Run from project root:
  python app/main.py --run
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.browser import BrowserManager  # noqa: E402
from app.checkout import run_checkout_flow, screenshot_fail  # noqa: E402
from app.config import AppConfig  # noqa: E402
from app.flashsale import run_product_flash_window  # noqa: E402
from app.timer_sync import get_ntp_offset_async  # noqa: E402
from app.logger import setup_logging  # noqa: E402
from app.login import run_interactive_login, verify_session  # noqa: E402
from app.notifier import TelegramNotifier  # noqa: E402

log = logging.getLogger("shopee_bot")


async def cmd_test(cfg: AppConfig) -> int:
    setup_logging(cfg.logs_dir, cfg.log_level)
    notifier = TelegramNotifier(cfg.telegram_bot_token, cfg.telegram_chat_id)

    lines = ["🧪 Shopee bot self-test"]
    try:
        off = await get_ntp_offset_async(cfg.ntp_server, cfg.ntp_sync_timeout_sec)
        lines.append(f"NTP offset vs system: {off:.4f}s ({cfg.ntp_server})")
    except Exception as exc:  # noqa: BLE001
        lines.append(f"NTP FAILED: {exc}")

    ms = await ping_shopee_latency_ms(cfg.shopee_base_url)
    lines.append(f"Ping Shopee HEAD: {ms:.1f}ms" if ms else "Ping Shopee: failed")

    st = cfg.storage_state_path
    lines.append(f"Storage state file: {st} ({'ok' if st.exists() and st.stat().st_size > 10 else 'missing'})")

    ok_sess = await verify_session(cfg)
    lines.append(f"Session check (heuristic): {'logged in' if ok_sess else 'not detected'}")

    await notifier.send("\n".join(lines))
    print("\n".join(lines))
    return 0 if ok_sess else 2


async def cmd_run(cfg: AppConfig) -> int:
    setup_logging(cfg.logs_dir, cfg.log_level)
    notifier = TelegramNotifier(cfg.telegram_bot_token, cfg.telegram_chat_id)
    await notifier.send("🚀 Shopee flash-sale bot started.")

    products = cfg.resolved_products()
    if not products:
        log.error("No PRODUCT_URL or PRODUCT_QUEUE_JSON entries.")
        await notifier.send("❌ Missing PRODUCT_URL / PRODUCT_QUEUE_JSON.")
        return 1

    if not cfg.storage_state_path.exists() or cfg.storage_state_path.stat().st_size < 10:
        log.error("No cookies/storage. Run: python app/main.py --login")
        await notifier.send("❌ No storage_state.json — run --login first.")
        return 1

    mgr = BrowserManager(cfg)
    await mgr.start(headed=False)
    page = await mgr.new_page()
    exit_code = 0
    try:
        ntp_off = await get_ntp_offset_async(cfg.ntp_server, cfg.ntp_sync_timeout_sec)
        log.info("Using NTP offset %.4fs", ntp_off)

        for idx, product in enumerate(products):
            log.info("Product %s/%s: %s", idx + 1, len(products), product.get("url"))
            try:
                ok, detail = await run_product_flash_window(
                    page,
                    cfg,
                    product,
                    notifier,
                    ntp_offset=ntp_off,
                    cancel_event=None,
                )
                if not ok:
                    shot = await screenshot_fail(page, cfg.screenshots_dir, f"buy_{idx}")
                    await notifier.send(f"❌ Buy step failed: {detail}\nShot: {shot!s}")
                    exit_code = 3
                    continue

                ok_co, msg = await run_checkout_flow(page, cfg)
                if ok_co:
                    await notifier.send(f"✅ Checkout stage OK: {msg}")
                else:
                    shot = await screenshot_fail(page, cfg.screenshots_dir, f"checkout_{idx}")
                    await notifier.send(f"⚠️ Checkout: {msg}\nShot: {shot!s}")
                    exit_code = max(exit_code, 4)
            except Exception as exc:  # noqa: BLE001
                log.exception("Run failed: %s", exc)
                shot = await screenshot_fail(page, cfg.screenshots_dir, f"error_{idx}")
                await notifier.send(f"❌ Error: {exc}\nShot: {shot!s}")
                exit_code = 5
    finally:
        await mgr.close()
        await notifier.send("🏁 Bot run finished.")
    return exit_code


def main() -> None:
    parser = argparse.ArgumentParser(description="Shopee flash sale bot (Playwright)")
    parser.add_argument("--login", action="store_true", help="Interactive login and save session")
    parser.add_argument("--run", action="store_true", help="Execute flash sale + checkout flow")
    parser.add_argument("--test", action="store_true", help="NTP / Telegram / session smoke test")
    parser.add_argument("--env", type=str, default=None, help="Path to .env file")
    args = parser.parse_args()

    env_path = Path(args.env) if args.env else ROOT / ".env"
    cfg = AppConfig.from_env(env_path if env_path.exists() else None)

    if args.login:
        asyncio.run(run_interactive_login(cfg))
        return
    if args.test:
        raise SystemExit(asyncio.run(cmd_test(cfg)))
    if args.run:
        raise SystemExit(asyncio.run(cmd_run(cfg)))

    parser.print_help()


if __name__ == "__main__":
    main()
