"""Фото-фон за ключовими словами новини: Pixabay (основний) або Pexels. Обидва безкоштовні, з комерційним використанням."""
import io
import json
import os
import urllib.parse
import urllib.request

from PIL import Image

KEY = os.environ.get("PEXELS_API_KEY", "")
PIXABAY = os.environ.get("PIXABAY_API_KEY", "")


def _get(url, headers=None, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": "news-radar/1.0", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _pixabay(query, avoid, seed):
    for q in (query, " ".join(query.split()[:2])):
        try:
            url = "https://pixabay.com/api/?" + urllib.parse.urlencode(
                {"key": PIXABAY, "q": q[:90], "image_type": "photo", "orientation": "horizontal",
                 "per_page": 30, "safesearch": "true", "min_width": 1280, "order": "popular"})
            data = json.loads(_get(url))
        except Exception as e:
            print("[pixabay]", type(e).__name__, str(e)[:120])
            return None
        hits = [h for h in data.get("hits", []) if f"pb{h['id']}" not in set(avoid)]
        if not hits:
            continue
        h = hits[seed % min(len(hits), 12)]
        try:
            img = Image.open(io.BytesIO(_get(h.get("largeImageURL") or h["webformatURL"]))).convert("RGB")
            return img, f"pb{h['id']}", "Pixabay"
        except Exception as e:
            print("[pixabay img]", type(e).__name__, e)
            return None
    return None


def find(query, avoid=(), seed=0):
    """Повертає (PIL.Image, photo_id, підпис) або None. avoid: id фото, які вже були нещодавно."""
    if PIXABAY and query:
        return _pixabay(query, avoid, seed)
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
