"""Різні картинки під тип новини: ціна, цитата, алерт, було→стало, геополітика, лістинг, цифра, заголовок.
Кожен тип має кілька палітр і варіантів компонування, вибір залежить від тексту новини, тож картинки не однакові."""
import hashlib
import re

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from .image import W, H, font, wrap, render_wg

# ── палітри: (фон1, фон2, головний текст, другорядний, акцент)
PALETTES = {
    "dark":    [((12, 14, 24), (24, 28, 46), (255, 255, 255), (150, 156, 180), (99, 132, 255)),
                ((10, 20, 18), (18, 38, 32), (255, 255, 255), (140, 170, 158), (46, 204, 135)),
                ((24, 12, 20), (46, 20, 34), (255, 255, 255), (186, 150, 166), (255, 99, 146)),
                ((16, 16, 16), (34, 34, 34), (255, 255, 255), (160, 160, 160), (255, 196, 0))],
    "light":   [((248, 246, 240), (240, 236, 226), (22, 22, 26), (118, 114, 106), (37, 99, 235)),
                ((244, 247, 250), (228, 235, 243), (16, 24, 40), (100, 112, 130), (14, 116, 144)),
                ((252, 244, 236), (244, 230, 216), (40, 24, 16), (130, 104, 86), (194, 65, 12))],
    "alert":   [((14, 6, 8), (40, 8, 14), (255, 255, 255), (220, 160, 166), (239, 51, 64)),
                ((18, 10, 4), (44, 22, 6), (255, 255, 255), (220, 182, 150), (255, 122, 26))],
}

def _star(d, cx, cy, r, col):
    import math
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.4
        a = -math.pi / 2 + i * math.pi / 5
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=col)


def _hbands(d, x, y, w, h, cols):
    for j, c in enumerate(cols):
        d.rectangle([x, y + h * j / len(cols), x + w, y + h * (j + 1) / len(cols)], fill=c)


def _vbands(d, x, y, w, h, cols):
    for j, c in enumerate(cols):
        d.rectangle([x + w * j / len(cols), y, x + w * (j + 1) / len(cols), y + h], fill=c)


def _flag(d, code, x, y, w=150, h=100):
    """Малює спрощений, але впізнаваний прапор. Повертає False, якщо прапора немає в наборі."""
    import math
    R, Wt = (200, 16, 46), (255, 255, 255)
    if code == "US":
        for i in range(13):
            d.rectangle([x, y + h * i / 13, x + w, y + h * (i + 1) / 13], fill=(178, 34, 52) if i % 2 == 0 else Wt)
        d.rectangle([x, y, x + w * 0.42, y + h * 7 / 13], fill=(60, 59, 110))
        for r_ in range(4):
            for c_ in range(5):
                _star(d, x + 8 + c_ * w * 0.08, y + 8 + r_ * h * 0.12, 3.2, Wt)
    elif code == "CN":
        d.rectangle([x, y, x + w, y + h], fill=(222, 41, 16))
        _star(d, x + w * 0.17, y + h * 0.27, h * 0.16, (255, 222, 0))
        for dx, dy in ((0.34, 0.1), (0.4, 0.2), (0.4, 0.35), (0.34, 0.45)):
            _star(d, x + w * dx, y + h * dy, h * 0.05, (255, 222, 0))
    elif code == "EU":
        d.rectangle([x, y, x + w, y + h], fill=(0, 51, 153))
        for i in range(12):
            a = i * math.pi / 6
            _star(d, x + w / 2 + h * 0.32 * math.cos(a), y + h / 2 + h * 0.32 * math.sin(a), h * 0.055, (255, 204, 0))
    elif code == "JP":
        d.rectangle([x, y, x + w, y + h], fill=Wt)
        d.ellipse([x + w / 2 - h * 0.3, y + h * 0.2, x + w / 2 + h * 0.3, y + h * 0.8], fill=(188, 0, 45))
    elif code == "GB":
        d.rectangle([x, y, x + w, y + h], fill=(1, 33, 105))
        d.line([(x, y), (x + w, y + h)], fill=Wt, width=int(h * 0.2))
        d.line([(x, y + h), (x + w, y)], fill=Wt, width=int(h * 0.2))
        d.line([(x, y), (x + w, y + h)], fill=R, width=int(h * 0.07))
        d.line([(x, y + h), (x + w, y)], fill=R, width=int(h * 0.07))
        d.rectangle([x + w / 2 - h * 0.17, y, x + w / 2 + h * 0.17, y + h], fill=Wt)
        d.rectangle([x, y + h / 2 - h * 0.17, x + w, y + h / 2 + h * 0.17], fill=Wt)
        d.rectangle([x + w / 2 - h * 0.1, y, x + w / 2 + h * 0.1, y + h], fill=R)
        d.rectangle([x, y + h / 2 - h * 0.1, x + w, y + h / 2 + h * 0.1], fill=R)
    elif code == "CH":
        d.rectangle([x, y, x + w, y + h], fill=(213, 43, 30))
        d.rectangle([x + w / 2 - h * 0.09, y + h * 0.2, x + w / 2 + h * 0.09, y + h * 0.8], fill=Wt)
        d.rectangle([x + w / 2 - h * 0.3, y + h / 2 - h * 0.09, x + w / 2 + h * 0.3, y + h / 2 + h * 0.09], fill=Wt)
    elif code in HBANDS:
        _hbands(d, x, y, w, h, HBANDS[code])
    elif code in VBANDS:
        _vbands(d, x, y, w, h, VBANDS[code])
    else:
        return False
    d.rectangle([x, y, x + w, y + h], outline=(120, 120, 130), width=2)
    return True


HBANDS = {"UA": [(0, 87, 183), (255, 215, 0)], "RU": [(255, 255, 255), (0, 57, 166), (213, 43, 30)],
          "DE": [(0, 0, 0), (221, 0, 0), (255, 206, 0)], "PL": [(255, 255, 255), (220, 20, 60)],
          "NL": [(174, 28, 40), (255, 255, 255), (33, 70, 139)], "AT": [(237, 41, 57), (255, 255, 255), (237, 41, 57)],
          "HU": [(206, 41, 57), (255, 255, 255), (71, 112, 80)]}
VBANDS = {"FR": [(0, 85, 164), (255, 255, 255), (239, 65, 53)], "IT": [(0, 146, 70), (255, 255, 255), (206, 43, 55)],
          "IE": [(22, 155, 98), (255, 255, 255), (255, 136, 62)], "BE": [(0, 0, 0), (253, 218, 36), (239, 51, 64)]}
NAMES = {"NL": "Netherlands", "AT": "Austria", "HU": "Hungary", "IT": "Italy", "IE": "Ireland",
         "BE": "Belgium", "US": "United States", "CN": "China", "EU": "European Union", "UA": "Ukraine", "RU": "Russia",
         "JP": "Japan", "GB": "United Kingdom", "DE": "Germany", "FR": "France", "IR": "Iran", "IL": "Israel",
         "IN": "India", "KR": "South Korea", "PL": "Poland", "CA": "Canada", "SA": "Saudi Arabia",
         "TR": "Turkey", "BR": "Brazil", "CH": "Switzerland", "AE": "UAE"}


def _seed(text):
    return int(hashlib.md5((text or "x").encode()).hexdigest(), 16)


def _clean(s):
    s = re.sub(r"[\U0001F1E6-\U0001F1FF]{2}\s*", "", s or "")
    s = re.sub(r"[\U0001F300-\U0001FAFF☀-➿]\s*", "", s)
    return re.sub(r"^(JUST IN|BREAKING)\s*:\s*", "", s.strip())


_PHOTO = None      # (PIL.Image, фотограф) — встановлює render_auto, якщо знайдено фото
_CREDIT = ""


def _p(pal):
    """З фото-фоном текст завжди світлий, акцент лишається з палітри (але не темний)."""
    if _PHOTO is None:
        return pal
    acc = pal[4] if sum(pal[4]) > 250 else (99, 132, 255)
    return ((0, 0, 0), (0, 0, 0), (255, 255, 255), (214, 214, 222), acc)


def _photo_bg(photo, style):
    """Фото на весь кадр, затемнене зліва і знизу, щоб текст читався."""
    w, h = photo.size
    k = max(W / w, H / h)
    ph = photo.resize((int(w * k) + 1, int(h * k) + 1), Image.LANCZOS)
    x = (ph.width - W) // 2
    y = max(0, (ph.height - H) // 3)
    ph = ph.crop((x, y, x + W, y + H))
    from PIL import ImageEnhance
    ph = ImageEnhance.Contrast(ImageEnhance.Color(ph).enhance(1.1)).enhance(1.08)
    shade = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(shade)
    for xx in range(W):  # зліва темно під текстом, праворуч фото майже чисте
        t = xx / W
        a = 230 if t < 0.30 else int(230 - (t - 0.30) / 0.70 * (200 if style == 0 else 185))
        sd.line([(xx, 0), (xx, H)], fill=a)
    bottom = Image.new("L", (W, H), 0)
    bd = ImageDraw.Draw(bottom)
    for yy in range(H):
        bd.line([(0, yy), (W, yy)], fill=int(max(0, (yy - H * 0.78) / (H * 0.22)) * 210))
    top = Image.new("L", (W, H), 0)
    td = ImageDraw.Draw(top)
    for yy in range(160):
        td.line([(0, yy), (W, yy)], fill=int((1 - yy / 160) * 120))
    bottom = ImageChops.lighter(bottom, top)
    mask = ImageChops.lighter(shade, bottom)
    return Image.composite(Image.new("RGB", (W, H), (6, 7, 12)), ph, mask)


def _bg(pal, style):
    """Фото (якщо є) або вертикальний градієнт; style 1 додає розмите світіння акцентного кольору в куті."""
    if _PHOTO is not None:
        return _photo_bg(_PHOTO, style)
    c1, c2 = pal[0], pal[1]
    img = Image.new("RGB", (W, H), c1)
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / (H - 1)
        d.line([(0, y), (W, y)], fill=tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3)))
    if style == 1:
        glow = Image.new("RGB", (W, H), (0, 0, 0))
        k = 0.30 if sum(c1) < 300 else 0.10
        ImageDraw.Draw(glow).ellipse([W - 650, -350, W + 350, 550], fill=tuple(int(v * k) for v in pal[4]))
        glow = glow.filter(ImageFilter.GaussianBlur(150))
        img = ImageChops.add(img, glow) if sum(c1) < 300 else ImageChops.subtract(img, glow)
    return img


def _fit(d, text, name, size, max_w, min_size=26):
    f = font(name, size)
    while d.textlength(text, font=f) > max_w and size > min_size:
        size -= 4
        f = font(name, size)
    return f


def _block(d, text, box, name, sizes, color, max_lines, line_h=1.15, align="left"):
    x0, y0, x1, y1 = box
    for size in sizes:
        f = font(name, size)
        lines = wrap(d, text, f, x1 - x0, 99)
        if len(lines) <= max_lines and len(lines) * size * line_h <= (y1 - y0):
            break
    else:
        f = font(name, sizes[-1])
        lines = wrap(d, text, f, x1 - x0, max_lines)
        size = sizes[-1]
    y = y0
    for ln in lines:
        x = x0 if align == "left" else x0 + ((x1 - x0) - d.textlength(ln, font=f)) / 2
        d.text((x, y), ln, font=f, fill=color)
        y += int(size * line_h)
    return y


def _frame(d, pal, *, tag, place, handle, sources, L=90, R=W - 90, center=False):
    """Шапка (тег + місце) і низ (джерело + нік) — спільні для всіх типів."""
    tf = font("Bold", 28)
    tw = d.textlength(tag, font=tf)
    x = L if not center else (W - tw - 40) / 2
    d.rounded_rectangle([x, 70, x + tw + 40, 70 + 52], radius=26, fill=pal[4])
    txt = (255, 255, 255) if sum(pal[4]) < 600 else (20, 20, 20)
    d.text((x + 20, 80), tag, font=tf, fill=txt)
    if place and not center:
        d.text((x + tw + 64, 80), place.upper()[:24], font=font("SemiBold", 28), fill=pal[3])
    hf = font("Bold", 30)
    d.text((R - d.textlength(handle, font=hf), H - 78), handle, font=hf, fill=pal[2])
    foot = ("Source: " + sources)[:60] if sources else ""
    if _CREDIT:
        foot = (foot + "   ·   " if foot else "") + ("Photo: Pixabay" if _CREDIT == "Pixabay" else f"Photo: {_CREDIT[:28]} / Pexels")
    if foot:
        d.text((L, H - 76), foot, font=font("Regular", 24), fill=pal[3])


# ── шаблони ────────────────────────────────────────────────────────────────

def quote_card(path, *, quote, speaker, headline, tag, place, handle, sources, seed):
    pal = _p((PALETTES["dark"] + PALETTES["light"])[seed % 7])
    img = _bg(pal, seed % 2)
    d = ImageDraw.Draw(img)
    _frame(d, pal, tag=tag, place=place, handle=handle, sources=sources)
    d.text((76, 120), "“", font=font("ExtraBold", 300), fill=pal[4])
    q = quote + "”"
    for size in (104, 96, 88, 80, 72, 64, 56):
        n = len(wrap(d, q, font("ExtraBold", size), W - 220, 99))
        if n <= 4 and n * size * 1.15 <= 380:
            break
    top = 290 + max(0, int((380 - n * size * 1.15) / 2))
    y = _block(d, q, (110, top, W - 110, 720), "ExtraBold", (size,), pal[2], 4)
    d.line([(112, y + 30), (190, y + 30)], fill=pal[4], width=6)
    d.text((210, y + 10), speaker[:60], font=font("SemiBold", 38), fill=pal[3])
    img.save(path, "PNG", optimize=True)


def alert_card(path, *, value, label, headline, tag, place, handle, sources, seed):
    pal = _p(PALETTES["alert"][seed % 2])
    img = _bg(pal, 0)
    d = ImageDraw.Draw(img)
    # попереджувальні смуги згори
    for i in range(-2, 40):
        x = i * 70
        d.polygon([(x, 0), (x + 35, 0), (x + 5, 30), (x - 30, 30)], fill=pal[4])
    _frame(d, pal, tag=tag, place=place, handle=handle, sources=sources)
    y = 190
    if value:
        vf = _fit(d, value, "ExtraBold", 230, W - 180)
        d.text((84, y), value, font=vf, fill=pal[4])
        y += vf.size + 36
        if label:
            d.text((92, y), label.upper()[:48], font=font("Bold", 40), fill=pal[2])
            y += 80
    _block(d, headline, (92, y + 10, W - 92, H - 110), "SemiBold", (54, 48, 42, 38), pal[3], 3)
    img.save(path, "PNG", optimize=True)


def change_card(path, *, before, after, label, headline, mood, tag, place, handle, sources, seed):
    pal = _p((PALETTES["light"] + PALETTES["dark"])[seed % 7])
    img = _bg(pal, seed % 2)
    d = ImageDraw.Draw(img)
    _frame(d, pal, tag=tag, place=place, handle=handle, sources=sources)
    up, down = (22, 163, 94), (226, 54, 72)
    col = up if mood == "up" else down if mood == "down" else pal[4]
    y = 200
    bf = _fit(d, before, "Bold", 150, 520)
    af = _fit(d, after, "ExtraBold", 190, 640)
    d.text((90, y + 30), before, font=bf, fill=pal[3])
    bx = 90 + d.textlength(before, font=bf) + 50
    cy = y + 30 + bf.size * 0.62
    d.line([(bx, cy), (bx + 120, cy)], fill=col, width=14)
    d.polygon([(bx + 150, cy), (bx + 110, cy - 34), (bx + 110, cy + 34)], fill=col)
    d.text((bx + 190, y), after, font=af, fill=col)
    y += af.size + 30
    if label:
        d.text((92, y), label[:60], font=font("SemiBold", 40), fill=pal[3])
        y += 70
    _block(d, headline, (92, y + 20, W - 92, H - 110), "Bold", (56, 50, 44, 40), pal[2], 3)
    img.save(path, "PNG", optimize=True)


def geo_card(path, *, countries, headline, tag, place, handle, sources, seed):
    pal = _p(PALETTES["dark"][seed % 4])
    img = _bg(pal, 1)
    d = ImageDraw.Draw(img)
    _frame(d, pal, tag=tag, place=place, handle=handle, sources=sources)
    codes = [c.upper() for c in countries if c and c.upper() in NAMES][:3]
    x, y = 90, 170
    nf = font("Bold", 40)
    while len(codes) > 1 and sum(172 + d.textlength(NAMES[c], font=nf) + 40 for c in codes) > W - 180:
        codes = codes[:-1]
    for i, c in enumerate(codes):
        if _flag(d, c, x, y):
            x += 150 + 22
        d.text((x, y + 26), NAMES[c], font=nf, fill=pal[2])
        x += d.textlength(NAMES[c], font=nf) + 40
        if i < len(codes) - 1:
            d.text((x - 24, y + 26), "\u00B7", font=nf, fill=pal[4])
            x += 20
    top = y + 150 if codes else 190
    _block(d, headline, (90, top, W - 90, H - 120), "ExtraBold", (88, 80, 72, 64, 56), pal[2], 4)
    img.save(path, "PNG", optimize=True)


def listing_card(path, *, exchange, ticker, action, headline, tag, place, handle, sources, seed):
    pal = _p((PALETTES["light"] + PALETTES["dark"])[seed % 7])
    img = _bg(pal, seed % 2)
    d = ImageDraw.Draw(img)
    _frame(d, pal, tag=tag, place=place, handle=handle, sources=sources)
    act = (action or "LISTING").upper()[:12]
    col = (226, 54, 72) if "DELIST" in act else (22, 163, 94)
    ef = _fit(d, exchange or "Exchange", "ExtraBold", 170, W - 180)
    d.text((86, 170), exchange, font=ef, fill=pal[2])
    y = 170 + ef.size + 40
    af = font("Bold", 44)
    aw = d.textlength(act, font=af)
    d.rounded_rectangle([90, y, 90 + aw + 50, y + 74], radius=14, fill=col)
    d.text((115, y + 12), act, font=af, fill=(255, 255, 255))
    if ticker:
        tf = font("ExtraBold", 74)
        d.text((90 + aw + 90, y - 4), "$" + ticker.lstrip("$").upper()[:10], font=tf, fill=col)
    _block(d, headline, (92, y + 120, W - 92, H - 110), "SemiBold", (50, 44, 40), pal[3], 3)
    img.save(path, "PNG", optimize=True)


def number_card(path, *, value, label, headline, mood, tag, place, handle, sources, seed):
    pal = _p((PALETTES["dark"] + PALETTES["light"])[(seed >> 3) % 7])
    img = _bg(pal, seed % 2)
    d = ImageDraw.Draw(img)
    center = seed % 3 == 0
    _frame(d, pal, tag=tag, place=place, handle=handle, sources=sources, center=center)
    up, down = (22, 163, 94), (226, 54, 72)
    col = up if mood == "up" else down if mood == "down" else pal[4]
    vf = _fit(d, value, "ExtraBold", 260, W - 180)
    vw = d.textlength(value, font=vf)
    x = (W - vw) / 2 if center else 84
    d.text((x, 170), value, font=vf, fill=col)
    y = 170 + vf.size + 36
    if label:
        lf = font("SemiBold", 42)
        lx = (W - d.textlength(label[:50], font=lf)) / 2 if center else 92
        d.text((lx, y), label[:50], font=lf, fill=pal[3])
        y += 80
    _block(d, headline, (92, y + 20, W - 92, H - 110), "Bold", (56, 50, 44, 40), pal[2], 3,
           align="center" if center else "left")
    img.save(path, "PNG", optimize=True)


def headline_card(path, *, headline, tag, place, handle, sources, seed, category=""):
    pal = _p((PALETTES["dark"] + PALETTES["light"])[(seed >> 5) % 7])
    img = _bg(pal, 1)
    d = ImageDraw.Draw(img)
    _frame(d, pal, tag=tag, place=place, handle=handle, sources=sources)
    d.rectangle([90, 180, 102, 640], fill=pal[4])
    _block(d, headline, (140, 180, W - 100, H - 130), "ExtraBold", (100, 92, 84, 76, 68, 60), pal[2], 5)
    img.save(path, "PNG", optimize=True)


# ── вибір шаблону ──────────────────────────────────────────────────────────

def render_auto(path, r, *, series=None, price_value="", price_label="", change="", mood="neutral",
                sources="", handle="@Ltes8194", tag="JUST IN", photo=None):
    """r: відповідь ШІ для новини; photo: (PIL.Image, фотограф) або None. Повертає назву шаблону."""
    global _PHOTO, _CREDIT
    _PHOTO, _CREDIT = (photo[0], photo[1]) if photo else (None, "")
    try:
        return _render_auto(path, r, series=series, price_value=price_value, price_label=price_label,
                            change=change, mood=mood, sources=sources, handle=handle, tag=tag)
    finally:
        _PHOTO, _CREDIT = None, ""


def _render_auto(path, r, *, series, price_value, price_label, change, mood, sources, handle, tag):
    v = r.get("visual") or {}
    card = r.get("card") or {}
    kind = (v.get("type") or "").lower()
    headline = _clean(r.get("post_wg"))
    seed = _seed(headline)
    place = (r.get("place") or "")[:24]
    common = dict(tag=tag, place=place, handle=handle, sources=sources)
    value = card.get("value") or ""
    label = card.get("value_label") or ""
    mood = mood if mood != "neutral" else card.get("mood", "neutral")

    if kind == "price" and series and _PHOTO is None:
        render_wg(path, subject=card.get("subject") or place or "Markets", value=price_value or value,
                  label=price_label or label, change=change, side_value=card.get("side_value", ""),
                  side_label=card.get("side_label", ""), mood=mood, series=series, headline=headline,
                  sources=sources, handle=handle, tag=tag)
        return "price"
    if kind == "quote" and v.get("quote"):
        quote_card(path, quote=_clean(v["quote"])[:160], speaker=v.get("speaker") or "", headline=headline,
                   seed=seed, **common)
        return "quote"
    if kind == "alert":
        alert_card(path, value=value, label=label, headline=headline, seed=seed, **common)
        return "alert"
    if kind == "change" and v.get("before") and v.get("after"):
        change_card(path, before=v["before"][:10], after=v["after"][:10], label=label, headline=headline,
                    mood=mood, seed=seed, **common)
        return "change"
    if kind == "geo":
        geo_card(path, countries=v.get("countries") or [], headline=headline, seed=seed, **common)
        return "geo"
    if kind == "listing" and v.get("exchange"):
        listing_card(path, exchange=v["exchange"][:20], ticker=v.get("ticker") or "", action=v.get("action"),
                     headline=headline, seed=seed, **common)
        return "listing"
    if kind == "price" and _PHOTO is not None and (price_value or value):
        number_card(path, value=price_value or value, label=(price_label or label) + (f"  {change}" if change else ""),
                    headline=headline, mood=mood, seed=seed, **common)
        return "price-photo"
    if value and kind in ("number", "price", "alert", "change", ""):
        number_card(path, value=value, label=label, headline=headline, mood=mood, seed=seed, **common)
        return "number"
    headline_card(path, headline=headline, seed=seed, **common)
    return "headline"
