"""Відправка в Telegram через Bot API (multipart без сторонніх бібліотек)."""
import json
import uuid
import urllib.request

from . import config


def _api(method, fields, files=None):
    url = f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}/{method}"
    boundary = uuid.uuid4().hex
    body = b""
    for k, v in fields.items():
        body += f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n".encode()
        body += str(v).encode() + b"\r\n"
    for k, (name, data, ctype) in (files or {}).items():
        body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"; filename=\"{name}\"\r\n"
                 f"Content-Type: {ctype}\r\n\r\n").encode() + data + b"\r\n"
    body += f"--{boundary}--\r\n".encode()
    req = urllib.request.Request(url, data=body,
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        # не друкуємо URL: у ньому токен
        raise RuntimeError(f"Telegram {method}: HTTP {e.code} {e.read()[:300]!r}") from None


def find_owner_chat():
    """Перший приватний чат, що написав боту /start. Для нового бота це власник."""
    resp = _api("getUpdates", {"timeout": 0, "allowed_updates": '["message"]'})
    for upd in resp.get("result", []):
        msg = upd.get("message") or {}
        chat = msg.get("chat") or {}
        if chat.get("type") == "private" and (msg.get("text") or "").startswith("/start"):
            return str(chat["id"])
    return None


def send_photo(png_path, caption):
    with open(png_path, "rb") as f:
        data = f.read()
    return _api("sendPhoto", {"chat_id": config.TELEGRAM_CHAT_ID, "caption": caption, "parse_mode": "HTML"},
                {"photo": ("card.png", data, "image/png")})


def send_text(text, reply_to=None):
    fields = {"chat_id": config.TELEGRAM_CHAT_ID, "text": text, "parse_mode": "HTML",
              "disable_web_page_preview": "true"}
    if reply_to:
        fields["reply_to_message_id"] = reply_to
        fields["allow_sending_without_reply"] = "true"
    return _api("sendMessage", fields)


def send_document(png_path, caption=""):
    with open(png_path, "rb") as f:
        data = f.read()
    return _api("sendDocument", {"chat_id": config.TELEGRAM_CHAT_ID, "caption": caption},
                {"document": ("card_1600x900.png", data, "image/png")})
