#!/usr/bin/env python3
"""THMH price monitor.

Fetches https://www.thmh.pl/cennik/, extracts the bulk price ("Luzem 1 tona")
of "Wegiel Groszek 26 PREMIUM" and compares it with the last known state.
Sends a Telegram notification when the price changes, disappears (brak/nie ma)
or the page structure breaks. Stdlib only - no external dependencies.
"""

import json
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

URL = "https://www.thmh.pl/cennik/"
PRODUCT_NAME = "Węgiel Groszek 26 PREMIUM"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)

SCRIPT_DIR = Path(__file__).resolve().parent
STATE_FILE = SCRIPT_DIR / "state.json"
CONFIG_FILE = SCRIPT_DIR / "config.json"
LOG_FILE = SCRIPT_DIR / "monitor.log"
TIMEOUT = 30

STATUS_PRICE = "PRICE"
STATUS_BRAK = "BRAK"
STATUS_UNKNOWN = "UNKNOWN"

# Matches the product heading and captures its first <p> block.
SECTION_RE = re.compile(
    re.escape(PRODUCT_NAME) + r".*?<p[^>]*>(.*?)</p>",
    re.IGNORECASE | re.DOTALL,
)
# "Luzem 1 tona - 1550": dash may be a hyphen, en/em dash or an HTML entity,
# price may contain spaces (e.g. "1 550") and an optional "zl" suffix.
PRICE_RE = re.compile(
    r"Luzem\s*1\s*tona\s*(?:[-–—]|&#8211;|&ndash;)?\s*([0-9][0-9\s ]*)",
    re.IGNORECASE,
)
BRAK_RE = re.compile(r"brak|nie\s+ma", re.IGNORECASE)


def log(line: str) -> None:
    """Append a timestamped line to the log file."""
    stamp = datetime.now().isoformat(timespec="seconds")
    with LOG_FILE.open("a", encoding="utf-8") as fh:
        fh.write(f"{stamp} {line}\n")


def fetch_page(url: str) -> str:
    """Download the page and return its HTML as text."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return resp.read().decode("utf-8", errors="replace")


def parse_page(html: str):
    """Return (status, price) for the monitored product.

    status: STATUS_PRICE (price found), STATUS_BRAK (brak/nie ma text),
    STATUS_UNKNOWN (product or price not found - structure changed?).
    """
    m = SECTION_RE.search(html)
    if not m:
        return STATUS_UNKNOWN, None
    section = m.group(1)
    pm = PRICE_RE.search(section)
    if pm:
        price = int(re.sub(r"[\s ]", "", pm.group(1)))
        return STATUS_PRICE, price
    if BRAK_RE.search(section):
        return STATUS_BRAK, None
    return STATUS_UNKNOWN, None


def load_config():
    """Read Telegram credentials from env vars or config.json."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not (token and chat_id) and CONFIG_FILE.exists():
        cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        token = token or str(cfg.get("telegram_bot_token", "")).strip()
        chat_id = chat_id or str(cfg.get("telegram_chat_id", "")).strip()
    if not (token and chat_id):
        raise SystemExit(
            "Missing Telegram config: set TELEGRAM_BOT_TOKEN and "
            "TELEGRAM_CHAT_ID env vars or create config.json "
            "(see config.example.json)."
        )
    return token, chat_id


def load_state():
    """Return the last saved state dict or None."""
    if not STATE_FILE.exists():
        return None
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def save_state(status: str, price) -> None:
    """Persist the current status; keep the last known price on BRAK/UNKNOWN."""
    STATE_FILE.write_text(
        json.dumps(
            {
                "status": status,
                "price": price,
                "updated": datetime.now().isoformat(timespec="seconds"),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def send_telegram(token: str, chat_id: str, text: str) -> None:
    """Send a plain-text message via the Telegram Bot API."""
    api = f"https://api.telegram.org/bot{token}/sendMessage"
    data = urllib.parse.urlencode({"chat_id": chat_id, "text": text}).encode()
    req = urllib.request.Request(api, data=data)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        body = json.loads(resp.read().decode("utf-8", errors="replace"))
    if not body.get("ok"):
        raise RuntimeError(f"Telegram API error: {body}")


def build_message(status, price, prev):
    """Decide whether a notification is needed; return its text or None."""
    if prev is None:
        # First run - one-time confirmation so the user knows it works.
        if status == STATUS_PRICE:
            return f"✅ Monitor THMH uruchomiony. {PRODUCT_NAME}: cena luzem {price} zł/t."
        if status == STATUS_BRAK:
            return (
                f"✅ Monitor THMH uruchomiony. {PRODUCT_NAME}: aktualnie BRAK "
                "(brak ceny na stronie)."
            )
        return (
            f"✅ Monitor THMH uruchomiony, ale nie znaleziono produktu na "
            "stronie - sprawdź ręcznie."
        )

    prev_status = prev.get("status")
    prev_price = prev.get("price")

    if status == STATUS_PRICE:
        if prev_price is not None and price != prev_price:
            return (
                f"💰 {PRODUCT_NAME}: cena luzem zmieniona "
                f"{prev_price} → {price} zł/t."
            )
        if prev_status != STATUS_PRICE:
            return f"✅ {PRODUCT_NAME}: cena wróciła na stronę: {price} zł/t."
        return None  # Nothing changed - stay silent.
    if status == STATUS_BRAK and prev_status != STATUS_BRAK:
        return (
            f"⚠️ {PRODUCT_NAME}: cena zniknęła ze strony (brak/nie ma). "
            f"Ostatnia znana: {prev_price} zł/t."
        )
    if status == STATUS_UNKNOWN and prev_status != STATUS_UNKNOWN:
        return (
            f"❓ Monitor THMH: nie znaleziono ceny {PRODUCT_NAME} - "
            "struktura strony mogła się zmienić."
        )
    return None


def main() -> int:
    try:
        token, chat_id = load_config()
    except SystemExit as exc:
        log(f"CONFIG ERROR: {exc}")
        print(exc, file=sys.stderr)
        return 1

    try:
        html = fetch_page(URL)
    except Exception as exc:
        log(f"FETCH ERROR: {exc}")
        try:
            send_telegram(token, chat_id, f"❗ Monitor THMH: błąd pobierania strony: {exc}")
        except Exception as texc:
            log(f"TELEGRAM ERROR: {texc}")
        return 1

    status, price = parse_page(html)
    prev = load_state()
    msg = build_message(status, price, prev)

    # Keep the last known price when the current state has none.
    keep_price = price if status == STATUS_PRICE else (prev or {}).get("price")
    save_state(status, keep_price)
    log(f"run status={status} price={price} notified={bool(msg)}")

    if msg:
        try:
            send_telegram(token, chat_id, msg)
        except Exception as exc:
            log(f"TELEGRAM ERROR: {exc}")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
