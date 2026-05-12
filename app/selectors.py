"""
Shopee UI selectors — site changes frequently.

Strategy: ordered fallback lists (CSS / text / role). Prefer first match.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SelectorBundle:
    """Grouped fallbacks for one logical control."""

    css: tuple[str, ...]
    text_contains: tuple[str, ...] = ()


# --- Login / session heuristics ---
LOGIN_INDICATORS = SelectorBundle(
    css=(
        'a[href*="login"]',
        '[data-cy="login_btn"]',
        "text=Login",
        "text=Masuk",
    ),
    text_contains=("login", "masuk", "log in"),
)

LOGGED_IN_HINTS = SelectorBundle(
    css=(
        '[href*="account"]',
        '[href*="user"]',
        ".navbar__username",
        "text=Keluar",
        "text=Logout",
    ),
    text_contains=("keluar", "logout", "akun saya"),
)

# --- Product page ---
BUY_NOW_BUTTON = SelectorBundle(
    css=(
        "button.btn.btn-solid-primary.btn--l",
        "button.btn-solid-primary",
        '[class*="btn-solid-primary"]',
        "button:has-text('Beli Sekarang')",
        "button:has-text('Beli dengan')",
        "button:has-text('Buy Now')",
    ),
    text_contains=("beli sekarang", "buy now"),
)

ADD_TO_CART = SelectorBundle(
    css=(
        "button.btn-tinted",
        "button:has-text('Keranjang')",
        "button:has-text('Tambah ke Keranjang')",
    ),
    text_contains=("keranjang", "cart"),
)

VARIATION_OPTION = SelectorBundle(
    css=(
        "button.product-variation",
        '[class*="product-variation"]',
        "button.selection-item",
        '[class*="variation"] button',
    ),
    text_contains=(),
)

# --- Checkout / shipping ---
CHECKOUT_BUTTON = SelectorBundle(
    css=(
        "button.stardust-button--primary",
        "button:has-text('Checkout')",
        "button:has-text('check out')",
    ),
    text_contains=("checkout", "check out"),
)

PLACE_ORDER = SelectorBundle(
    css=(
        "button:has-text('Buat Pesanan')",
        "button:has-text('Place Order')",
        "button:has-text('Bayar')",
    ),
    text_contains=("buat pesanan", "place order", "bayar"),
)

SHIPPING_ROW = SelectorBundle(
    css=(
        '[class*="shipping"]',
        ".address-item",
        '[data-cy="shipping_method"]',
    ),
)

VOUCHER_INPUT = SelectorBundle(
    css=(
        "input[placeholder*='Voucher']",
        "input[placeholder*='voucher']",
        "input[placeholder*='kode']",
    ),
    text_contains=(),
)

VOUCHER_APPLY = SelectorBundle(
    css=(
        "button:has-text('Pakai')",
        "button:has-text('Apply')",
        "button:has-text('Gunakan')",
    ),
)

# OTP / PIN / payment — detect to STOP before user action
PAYMENT_SENSITIVE = SelectorBundle(
    css=(
        "input[type='password']",
        "input[placeholder*='OTP']",
        "input[placeholder*='PIN']",
        "input[name*='otp']",
        "text=OTP",
        "text=PIN",
        "text=ShopeePay",
        "text=One-Time Password",
    ),
    text_contains=("otp", "pin", "verifikasi", "verification code"),
)

POPUP_CLOSE = SelectorBundle(
    css=(
        ".shopee-popup__close-btn",
        "svg.icon-close",
        '[aria-label="Close"]',
        "button:has-text('Tutup')",
    ),
)
