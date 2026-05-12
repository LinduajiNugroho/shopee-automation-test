# Shopee Flash Sale Bot (Playwright)

Bot otomatisasi browser untuk **mempercepat alur** *Buy Now → Checkout* pada Shopee, dengan **sesi login tersimpan**, **sinkronisasi NTP**, **notifikasi Telegram**, dan **henti sebelum OTP/PIN pembayaran**.

> **Peringatan hukum & kebijakan:** otomatisasi dapat melanggar Syarat Penggunaan Shopee. Gunakan risiko Anda sendiri; proyek ini untuk edukasi / penelitian keamanan & otomasi internal. Jangan menyalahgunakan untuk penipuan atau pembelian melanggar aturan platform.

## Fitur

- Login pertama kali (`--login`) → simpan `cookies/storage_state.json`
- Reuse session + deteksi dinding login
- Preload halaman produk, pilih variasi dari `.env`
- Timer flash sale dengan **ntplib** + tunggu hingga **T + TRIGGER_OFFSET_MS** (default **T − 100 ms**)
- Klik **Beli Sekarang** dengan fallback selector + retry
- Checkout: popup, pengiriman (heuristik), voucher opsional, **berhenti** saat indikator OTP/PIN
- Telegram: start, preload, trigger, sukses/gagal, error + screenshot
- Logging ke `logs/`, screenshot error ke `screenshots/`
- Optimasi: blok gambar/font, animasi dipangkas, headless, mode hemat memori

## Struktur

```
shopee-flashsale-bot/
├── app/
│   ├── main.py
│   ├── config.py
│   ├── login.py
│   ├── flashsale.py
│   ├── checkout.py
│   ├── browser.py
│   ├── notifier.py
│   ├── timer_sync.py
│   ├── selectors.py
│   ├── dom.py
│   ├── utils.py
│   └── logger.py
├── cookies/
├── logs/
├── screenshots/
├── deploy/
│   ├── shopee-bot.service
│   ├── cron.example
│   └── xvfb-login.sh
├── requirements.txt
├── .env.example
├── install.sh
├── main.py          # wrapper: python main.py --run
└── README.md
```

## Persyaratan

- Ubuntu Server LTS (disarankan 22.04+)
- Python **3.11+**
- Akses jaringan ke Shopee & Telegram API
- Untuk `--login` headful di VPS: **Xvfb** atau SSH X11 forwarding

## Instalasi cepat (VPS)

```bash
sudo apt-get update && sudo apt-get install -y git
git clone <repo-url> /opt/shopee-flashsale-bot
cd /opt/shopee-flashsale-bot
chmod +x install.sh deploy/xvfb-login.sh
sudo bash install.sh
source .venv/bin/activate
cp .env.example .env
nano .env   # isi PRODUCT_URL, FLASH_SALE_DATETIME, Telegram, dll.
```

### Playwright

`install.sh` sudah menjalankan `playwright install chromium`. Jika dependensi sistem kurang, jalankan:

```bash
source .venv/bin/activate
python -m playwright install-deps chromium
```

## Konfigurasi `.env`

| Variabel | Deskripsi |
|----------|-----------|
| `SHOPEE_BASE_URL` | Domain toko (mis. `https://shopee.co.id`) |
| `PRODUCT_URL` | URL produk |
| `VARIATION_1`, `VARIATION_2` | Teks pada chip varian |
| `PRODUCT_QUEUE_JSON` | Array JSON multi-produk (menggantikan single URL bila diisi) |
| `FLASH_SALE_DATETIME` | ISO 8601 waktu mulai flash sale |
| `TRIGGER_OFFSET_MS` | Default `-100` → klik 100 ms **sebelum** waktu yang dijadwalkan |
| `PRELOAD_SECONDS_BEFORE` | Mulai preload halaman N detik sebelum sale |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Notifikasi |
| `HEADLESS` | `true` di server |

**Contoh waktu (Jakarta +7):**

```
FLASH_SALE_DATETIME=2026-05-12T12:00:00+07:00
```

## Login pertama (simpan session)

**Opsi A — Xvfb di VPS:**

```bash
cd /opt/shopee-flashsale-bot
bash deploy/xvfb-login.sh
```

Selesaikan login di jendela Chromium; bot menyimpan `cookies/storage_state.json`.

**Opsi B — SSH dengan X11:**

```bash
ssh -X user@vps
cd /opt/shopee-flashsale-bot && source .venv/bin/activate
HEADLESS=false python main.py --login
```

## Perintah CLI

```bash
source .venv/bin/activate
python main.py --login   # login manual + simpan session
python main.py --run      # jalankan alur flash sale + checkout
python main.py --test     # NTP, ping Shopee, Telegram, cek session
```

Setara: `python app/main.py --run`.

## Systemd (auto start & restart)

1. Edit `deploy/shopee-bot.service` — ganti `User`/`Group` dan path jika bukan `/opt/shopee-flashsale-bot`.
2. Salin:

```bash
sudo cp deploy/shopee-bot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable shopee-bot.service
sudo systemctl start shopee-bot.service
sudo journalctl -u shopee-bot -f
```

Unit memakai `EnvironmentFile=.env` dan `Restart=on-failure`.

## Cron (jadwal flash sale tertentu)

Lihat `deploy/cron.example`. Pola umum: jalankan `python main.py --run` **beberapa menit sebelum** sale; penghitungan presisi tetap dari `FLASH_SALE_DATETIME` di `.env`.

## Telegram

1. Buat bot lewat [@BotFather](https://t.me/BotFather), salin token.
2. Dapatkan `chat_id` (mis. kirim pesan ke bot, lalu `https://api.telegram.org/bot<TOKEN>/getUpdates`).
3. Isi `TELEGRAM_BOT_TOKEN` dan `TELEGRAM_CHAT_ID` di `.env`.

## Debugging

- **Selector berubah:** sesuaikan `app/selectors.py` (fallback CSS / teks).
- **Session habis:** ulangi `--login`.
- **Timeout jaringan:** naikkan `NAVIGATION_TIMEOUT_MS` / `DEFAULT_TIMEOUT_MS`.
- **Screenshot:** cek `screenshots/` dan baris error di `logs/`.
- **Tes cepat:** kosongkan `FLASH_SALE_DATETIME` → bot akan klik *Beli Sekarang* segera setelah preload (hanya untuk debug, risiko checkout nyata).

## Arsitektur singkat

```mermaid
flowchart LR
  A[main.py CLI] --> B[BrowserManager]
  A --> C[flashsale.py]
  C --> D[timer_sync NTP]
  C --> E[Buy Now]
  A --> F[checkout.py]
  B --> G[Chromium + storage_state]
  F --> H[Stop before OTP]
  A --> I[notifier Telegram]
```

## Keterbatasan

- UI Shopee sering berubah; selector bersifat **best-effort**.
- Alur checkout bervariasi (promo, asuransi, modal). Review manual tetap disarankan.
- Bot **tidak** mengisi OTP bank / PIN ShopeePay — berhenti di layar sensitif.

## Lisensi

Contoh edukasi; tanggung jawab penggunaan sepenuhnya pada pengguna.
# shopee-automation-test
