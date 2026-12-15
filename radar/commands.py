"""Команди в Telegram: /pause, /resume, /now, /status, /help.
Запускається щохвилини з циклу в GitHub Actions. Код виходу 3 = просили /now."""
import json
import os
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from . import config, telegram

CONTROL = os.path.join("state", "control.json")
HELP = ("Команди радару:\n/now — зробити прохід зараз\n/pause — пауза (новини не приходять)\n"
        "/resume — продовжити\n/status — що з ботом")


def load():
    try:
        return json.load(open(CONTROL))
    except Exception:
        return {"offset": 0, "paused": False}


def save(c):
    os.makedirs("state", exist_ok=True)
    json.dump(c, open(CONTROL, "w"))


def status_text(c):
    try:
        st = json.load(open(os.path.join("state", "state.json")))
    except Exception:
        st = {}
    tz = ZoneInfo("Europe/Warsaw")
    today = datetime.now(tz).date()
    sent_today = sum(1 for s in st.get("sent", []) if datetime.fromtimestamp(s["ts"], tz).date() == today)
    last = st.get("last_run")
    last_s = datetime.fromtimestamp(last, tz).strftime("%H:%M") if last else "ще не було"
    return (("⏸ На паузі" if c.get("paused") else "▶️ Працює") + "\n"
            f"Останній прохід: {last_s}\nНадіслано сьогодні: {sent_today}\n"
            f"ШІ востаннє: {st.get('last_ai', '—')}\nРозклад: 10:00–18:00, кожні 30 хв")


def main():
    if not config.TELEGRAM_TOKEN:
        return 0
    c = load()
    owner = config.TELEGRAM_CHAT_ID
    if not owner:
        try:
            owner = json.load(open(os.path.join("state", "state.json"))).get("chat_id")
        except Exception:
            owner = None
    if not owner:
        return 0
    config.TELEGRAM_CHAT_ID = owner
    try:
        resp = telegram._api("getUpdates", {"offset": c.get("offset", 0), "timeout": 0,
                                            "allowed_updates": '["message"]'})
    except Exception as e:
        print("[commands]", str(e)[:150])
        return 0
    want_now = False
    for upd in resp.get("result", []):
        c["offset"] = upd["update_id"] + 1
        msg = upd.get("message") or {}
        if str((msg.get("chat") or {}).get("id")) != str(owner):
            continue                     # чужі чати ігноруємо
        cmd = (msg.get("text") or "").split("@")[0].strip().lower()
        if cmd == "/pause":
            c["paused"] = True
            telegram.send_text("⏸ Пауза. Новини не приходитимуть, поки не напишеш /resume.")
        elif cmd == "/resume":
            c["paused"] = False
            telegram.send_text("▶️ Продовжую за розкладом.")
        elif cmd == "/now":
            want_now = True
            telegram.send_text("🔎 Шукаю новини, хвилину…")
        elif cmd == "/status":
            telegram.send_text(status_text(c))
        elif cmd in ("/help", "/start"):
            telegram.send_text(HELP)
    save(c)
    return 3 if want_now else 0


def paused():
    return bool(load().get("paused"))


if __name__ == "__main__":
    sys.exit(main())
