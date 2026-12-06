"""Групування однакових новин з різних джерел і підрахунок незалежних джерел."""
import re

from . import config

STOP = set("""a an the of to in on for and or but with by at from as is are was were be been it its this that
these those into over after before about amid says said say will would could may might has have had new
just breaking report reports reportedly per via than up down more most out off not no yes now today""".split())

# Наші поняття-синоніми, щоб "BTC" і "Bitcoin" збігалися
SYN = {"btc": "bitcoin", "eth": "ethereum", "fed": "federalreserve", "fomc": "federalreserve",
       "usa": "us", "u.s.": "us", "president": "", "liquidated": "liquidation",
       "liquidations": "liquidation", "hacked": "hack", "exploited": "exploit"}


def tokens(text):
    text = text.lower().replace("federal reserve", "federalreserve")
    words = re.findall(r"[a-z][a-z0-9.&'-]+|\$?\d[\d,.]*[kmb%]?", text)
    out = set()
    for w in words:
        w = w.strip(".'-")
        w = SYN.get(w, w)
        if w and w not in STOP and len(w) > 1:
            out.add(w)
    return out


def numbers(text):
    return {n.replace(",", "") for n in re.findall(r"\d[\d,.]*\d|\d", text) if len(n) >= 2}


def relevant(item):
    t = (item["title"] + " " + item.get("summary", "")).lower()
    return any(k in t for k in config.KEYWORDS)


def similar(a, b):
    ta, tb = a["_tok"], b["_tok"]
    if not ta or not tb:
        return False
    inter = len(ta & tb)
    jac = inter / len(ta | tb)
    if jac >= 0.34:
        return True
    # спільне число (сума, ціна) + хоча б 2 спільні слова
    if numbers(a["title"]) & numbers(b["title"]) and inter >= 2:
        return True
    # короткий заголовок майже повністю всередині довшого
    small = min(len(ta), len(tb))
    return small >= 4 and inter / small >= 0.7


def source_key(src):
    s = src.lower()
    return s.replace("tg @", "").replace("the ", "").strip()


def build_clusters(items):
    """Жадібне групування. Повертає список кластерів: {items, sources}."""
    for it in items:
        it["_tok"] = tokens(it["title"])
    items = sorted(items, key=lambda x: x["ts"])
    clusters = []
    for it in items:
        for cl in clusters:
            if any(similar(it, other) for other in cl["items"]):
                cl["items"].append(it)
                break
        else:
            clusters.append({"items": [it]})
    for cl in clusters:
        cl["sources"] = sorted({source_key(i["source"]) for i in cl["items"]})
        cl["first_ts"] = min(i["ts"] for i in cl["items"])
    return clusters


def matches_text(cluster, title):
    probe = {"title": title, "_tok": tokens(title)}
    return any(similar(probe, it) for it in cluster["items"])
