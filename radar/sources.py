"""Збір новин: RSS/Atom, Google News RSS, публічні Telegram-канали. Лише стандартна бібліотека."""
import hashlib
import html
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from datetime import datetime

from . import config

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"


def _get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _clean(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _ts(value):
    if not value:
        return None
    value = value.strip()
    try:
        return parsedate_to_datetime(value).timestamp()
    except Exception:
        pass
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def item_id(url, title):
    return hashlib.sha1((url or title).encode("utf-8", "ignore")).hexdigest()[:16]


def _local(tag):
    return tag.rsplit("}", 1)[-1].lower()


def parse_feed(raw, default_source):
    """RSS 2.0 і Atom. Повертає список словників."""
    out = []
    root = ET.fromstring(raw)
    for el in root.iter():
        if _local(el.tag) not in ("item", "entry"):
            continue
        f = {}
        for ch in el:
            name = _local(ch.tag)
            if name == "link":
                f["link"] = ch.attrib.get("href") or (ch.text or "")
            elif name == "source":
                f["source"] = (ch.text or "").strip()
            elif name in ("title", "description", "summary", "pubdate", "published", "updated", "date"):
                f.setdefault(name, ch.text or "")
        title = _clean(f.get("title"))
        if not title:
            continue
        source = f.get("source") or default_source
        # Google News додає " - Reuters" у кінець заголовка
        if f.get("source") and title.endswith(" - " + f["source"]):
            title = title[: -len(" - " + f["source"])]
        out.append({
            "title": title,
            "summary": _clean(f.get("description") or f.get("summary"))[:400],
            "url": (f.get("link") or "").strip(),
            "source": source,
            "ts": _ts(f.get("pubdate") or f.get("published") or f.get("updated") or f.get("date")),
        })
    return out


def parse_telegram(raw, channel):
    page = raw.decode("utf-8", "ignore")
    out = []
    blocks = page.split('class="tgme_widget_message_wrap')[1:]
    for b in blocks:
        post = re.search(r'data-post="([^"]+)"', b)
        text = re.search(r'class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', b, re.S)
        when = re.search(r'<time datetime="([^"]+)"', b)
        if not (post and text):
            continue
        body = text.group(1).replace("<br/>", "\n").replace("<br>", "\n")
        body = _clean(body)
        # прибираємо службові хвости каналу
        body = re.sub(r"(🔴|❗)?\s*(Source:.*|Live Crypto Liquidations.*)$", "", body).strip()
        body = re.sub(r"@\w+$", "", body).strip()
        if len(body) < 15:
            continue
        out.append({
            "title": body[:300],
            "summary": "",
            "url": "https://t.me/" + post.group(1),
            "source": "TG @" + channel,
            "ts": _ts(when.group(1)) if when else None,
        })
    return out


def _fetch(job):
    kind, name, url = job
    try:
        raw = _get(url)
        items = parse_telegram(raw, name) if kind == "tg" else parse_feed(raw, name)
        return name, items, None
    except Exception as e:  # одне впале джерело не зупиняє решту
        return name, [], f"{name}: {type(e).__name__} {e}"[:200]


def collect():
    jobs = [("tg", ch, f"https://t.me/s/{ch}") for ch in config.TG_CHANNELS]
    jobs += [("rss", n, u) for n, u in config.RSS_FEEDS.items()]
    for q in config.GNEWS_QUERIES:
        url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(q + " when:2h")
               + "&hl=en-US&gl=US&ceid=US:en")
        jobs.append(("rss", "Google News", url))

    items, errors, stats = [], [], {}
    with ThreadPoolExecutor(max_workers=12) as ex:
        for name, got, err in ex.map(_fetch, jobs):
            items += got
            stats[name] = stats.get(name, 0) + len(got)
            if err:
                errors.append(err)
    collect.stats = stats

    now = time.time()
    fresh = []
    for it in items:
        if it["ts"] is None:
            it["ts"] = now  # без дати вважаємо свіжою; дубль відсіє стан
        if now - it["ts"] <= config.MAX_AGE_MIN * 60 and it["ts"] <= now + 600:
            it["id"] = item_id(it["url"], it["title"])
            fresh.append(it)
    return fresh, errors
