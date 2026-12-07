"""Фото-фон із Pexels за ключовими словами новини (безкоштовно, дозволено комерційне використання)."""
import io
import json
import os
import urllib.parse
import urllib.request

from PIL import Image

KEY = os.environ.get("PEXELS_API_KEY", "")


def _get(url, headers=None, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": "news-radar/1.0", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def find(query, avoid=(), seed=0):
    """Повертає (PIL.Image, photo_id, фотограф) або None. avoid: id фото, які вже були нещодавно."""
    if not KEY or not query:
        return None
    for q in (query, " ".join(query.split()[:2])):
        try:
            url = "https://api.pexels.com/v1/search?" + urllib.parse.urlencode(
                {"query": q, "orientation": "landscape", "per_page": 30, "size": "large"})
            data = json.loads(_get(url, {"Authorization": KEY}))
        except Exception as e:
            print("[pexels]", type(e).__name__, e)
            return None
        photos = [p for p in data.get("photos", []) if p["id"] not in set(avoid)]
        if not photos:
            continue
        p = photos[seed % min(len(photos), 12)]  # з перших 12 найрелевантніших, різні для різних новин
        try:
            raw = _get(p["src"].get("large2x") or p["src"]["original"])
            img = Image.open(io.BytesIO(raw)).convert("RGB")
            return img, p["id"], p.get("photographer", "")
        except Exception as e:
            print("[pexels img]", type(e).__name__, e)
            return None
    return None
