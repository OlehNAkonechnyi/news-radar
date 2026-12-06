"""Картинка 1600×900 у стилі акаунта: темний градієнт, світіння, надзаголовок, заголовок, цифри, висновок."""
import os
import time

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H = 1600, 900
FONTS = os.path.join(os.path.dirname(os.path.dirname(__file__)), "fonts")
BG_TOP, BG_BOTTOM = (0x0b, 0x0a, 0x16), (0x17, 0x14, 0x2b)
SUB, GREY, WHITE = (0xc9, 0xc6, 0xe6), (0xa3, 0xa1, 0xc2), (255, 255, 255)

ACCENTS = {
    "crypto": (124, 108, 255), "regulation": (124, 108, 255), "markets": (92, 200, 255),
    "macro": (242, 184, 75), "geopolitics": (242, 184, 75),
    "hack": (255, 84, 112), "liquidations": (255, 140, 66),
}


def font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, f"Inter-{name}.otf"), size)


def wrap(draw, text, fnt, max_w, max_lines):
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if draw.textlength(test, font=fnt) <= max_w:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        while draw.textlength(lines[-1] + "…", font=fnt) > max_w and " " in lines[-1]:
            lines[-1] = lines[-1].rsplit(" ", 1)[0]
        lines[-1] += "…"
    return lines


def fit_title(draw, text, max_w, max_lines=3):
    for size in (96, 88, 80, 72, 64, 58):
        f = font("ExtraBold", size)
        lines = wrap(draw, text, f, max_w, 99)
        if len(lines) <= max_lines:
            return f, lines, size
    f = font("ExtraBold", 58)
    return f, wrap(draw, text, f, max_w, max_lines), 58


def render(path, *, category, place, headline, subline, stats, takeaway, handle, breaking=False):
    accent = ACCENTS.get(category, ACCENTS["crypto"])
    img = Image.new("RGB", (W, H))
    px = ImageDraw.Draw(img)
    for y in range(H):  # вертикальний градієнт
        t = y / (H - 1)
        px.line([(0, y), (W, y)], fill=tuple(int(BG_TOP[i] + (BG_BOTTOM[i] - BG_TOP[i]) * t) for i in range(3)))

    glow = Image.new("RGB", (W, H), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([W - 760, -380, W + 260, 520], fill=tuple(int(c * 0.38) for c in accent))
    gd.ellipse([-300, H - 260, 420, H + 260], fill=tuple(int(c * 0.22) for c in accent))
    glow = glow.filter(ImageFilter.GaussianBlur(170))
    img = ImageChops.screen(img, glow)
    d = ImageDraw.Draw(img)

    L, R = 110, W - 110
    # надзаголовок
    kicker_label = "BREAKING" if breaking else "JUST IN"
    date = time.strftime("%d.%m.%Y", time.gmtime())
    kicker = f"{kicker_label} · {category.upper()} · {place.upper()[:12]} · {date}"
    d.ellipse([L, 108, L + 18, 126], fill=accent)
    d.text((L + 34, 100), kicker, font=font("SemiBold", 28), fill=accent)

    # заголовок
    has_stats = bool(stats)
    title_w = (R - L)
    tf, tlines, tsize = fit_title(d, headline, title_w)
    sub_lines = wrap(d, subline, font("Regular", 38), title_w, 2)
    block_h = len(tlines) * int(tsize * 1.12) + 30 + len(sub_lines) * 54
    y = 170 if has_stats else max(170, (H - 140 - block_h) // 2 + 40)
    for line in tlines:
        d.text((L, y), line, font=tf, fill=WHITE)
        y += int(tsize * 1.12)

    # підзаголовок
    sf = font("Regular", 38)
    y += 22
    for line in sub_lines:
        y += 8
        d.text((L, y), line, font=sf, fill=SUB)
        y += 46

    # цифри
    if has_stats:
        y = max(y + 50, 560)
        col_w = (R - L) // 3
        for i, st in enumerate(stats[:3]):
            x = L + i * col_w
            d.rectangle([x, y, x + 6, y + 120], fill=accent)
            vf = font("Bold", 64)
            val = str(st.get("value", ""))[:10]
            while d.textlength(val, font=vf) > col_w - 60 and vf.size > 36:
                vf = font("Bold", vf.size - 4)
            d.text((x + 28, y - 4), val, font=vf, fill=WHITE)
            d.text((x + 30, y + 80), str(st.get("label", ""))[:28], font=font("Regular", 28), fill=GREY)

    # висновок і підпис
    if takeaway:
        d.text((L, H - 110), takeaway, font=font("MediumItalic", 34), fill=SUB)
    hf = font("SemiBold", 28)
    d.text((R - d.textlength(handle, font=hf), H - 106), handle, font=hf, fill=GREY)
    d.line([(L, H - 140), (R, H - 140)], fill=(46, 42, 78), width=2)

    img.save(path, "PNG", optimize=True)
    return path


# ---------------- Інформаційний стиль (як новинні картки Watcher Guru) ----------------
WG_BG = (12, 14, 20)
WG_PANEL = (22, 25, 34)
WG_RED = (230, 57, 70)
WG_NUM = (255, 196, 61)


def _is_num(word):
    return any(ch.isdigit() for ch in word)


def _wrap_words(draw, words, fnt, max_w):
    lines, cur = [], []
    for w in words:
        test = " ".join(cur + [w])
        if cur and draw.textlength(test, font=fnt) > max_w:
            lines.append(cur)
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(cur)
    return lines


def render_news(path, *, text, label="JUST IN", place="", sources="", handle="@Ltes8194", category="crypto"):
    """Картка-новина: плашка JUST IN, великий текст новини, цифри підсвічені, внизу джерела й підпис."""
    import re as _re
    body = _re.sub(r"^(JUST IN|BREAKING)\s*:\s*", "", text.strip(), flags=_re.I)
    body = _re.sub(r"[\U0001F1E6-\U0001F1FF]{2}\s*", "", body)  # прапори-емодзі шрифт не малює
    img = Image.new("RGB", (W, H), WG_BG)
    d = ImageDraw.Draw(img)
    accent = WG_RED if label == "BREAKING" else ACCENTS.get(category, WG_RED)
    if category in ("crypto", "regulation", "markets", "macro", "geopolitics"):
        accent = WG_RED

    # тонка рамка-панель
    d.rounded_rectangle([60, 60, W - 60, H - 60], radius=36, fill=WG_PANEL)
    d.rectangle([60, 60, 72, H - 60], fill=accent)

    L, R, top = 130, W - 130, 120
    # плашка JUST IN
    lf = font("ExtraBold", 40)
    lw = d.textlength(label, font=lf)
    d.rounded_rectangle([L, top, L + lw + 56, top + 70], radius=14, fill=accent)
    d.text((L + 28, top + 10), label, font=lf, fill=WHITE)
    if place:
        d.text((L + lw + 86, top + 14), place.upper()[:28], font=font("SemiBold", 34), fill=GREY)

    # текст новини, автопідбір розміру
    words = body.split()
    box_top, box_bottom = top + 120, H - 190
    for size in (92, 84, 76, 70, 64, 58, 52, 46):
        f = font("ExtraBold", size)
        lines = _wrap_words(d, words, f, R - L)
        lh = int(size * 1.18)
        if len(lines) * lh <= box_bottom - box_top:
            break
    y = box_top + max(0, (box_bottom - box_top - len(lines) * lh) // 2)
    space = d.textlength(" ", font=f)
    for line in lines:
        x = L
        for w in line:
            d.text((x, y), w, font=f, fill=WG_NUM if _is_num(w) else WHITE)
            x += d.textlength(w, font=f) + space
        y += lh

    # низ: джерела і підпис
    d.line([(L, H - 160), (R, H - 160)], fill=(48, 52, 66), width=2)
    sf = font("Regular", 30)
    if sources:
        d.text((L, H - 135), ("Source: " + sources)[:80], font=sf, fill=GREY)
    hf = font("Bold", 34)
    d.text((R - d.textlength(handle, font=hf), H - 138), handle, font=hf, fill=WHITE)
    img.save(path, "PNG", optimize=True)
    return path
