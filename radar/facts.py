"""Проста перевірка: чи є цифри з поста в текстах джерел. Не доводить правильність, лише ловить вигадані числа."""
import re
import unicodedata
from decimal import Decimal, InvalidOperation

NUM = re.compile(r"(?<![\w.])(?P<cur>\$|€|£)?\s*(?P<num>\d+(?:,\d{3})*(?:\.\d+)?)"
                 r"(?:\s*(?P<unit>percentage points|basis points|billion|million|trillion|thousand|bps|"
                 r"percent|[kmbt%]))?(?![\w.])", re.I)
MUL = {"k": 10**3, "thousand": 10**3, "m": 10**6, "million": 10**6, "b": 10**9, "billion": 10**9,
       "t": 10**12, "trillion": 10**12}


def _norm(s):
    return " ".join(unicodedata.normalize("NFKC", s or "").replace("−", "-").split()).casefold()


def numbers(s):
    out = set()
    for m in NUM.finditer(_norm(s)):
        try:
            n = Decimal(m["num"].replace(",", ""))
        except InvalidOperation:
            continue
        u = (m["unit"] or "").lower()
        n *= MUL.get(u, 1)
        unit = "%" if u in ("%", "percent") else "bps" if u in ("bps", "basis points") else ""
        if n < 10 and not unit and not m["cur"]:
            continue          # дрібні числа без одиниць ("3 days", "2 firms") не перевіряємо
        out.add((n.normalize(), unit))
    return out


def unsupported(res, cl):
    """Список чисел із поста/картинки, яких немає в заголовках і описах джерел."""
    evidence = " ".join(f"{i.get('title', '')} {i.get('summary', '')}" for i in cl["items"])
    pool = numbers(evidence)
    texts = [res.get("post_wg", ""), res.get("post_human", "")]
    card, vis = res.get("card") or {}, res.get("visual") or {}
    texts += [card.get("value", ""), vis.get("before", ""), vis.get("after", "")]
    bad = []
    for t in texts:
        for n, unit in numbers(t):
            label = (f"{int(n):,}" if n == n.to_integral_value() else str(n)) + unit
            if (n, unit) not in pool and label not in bad:
                bad.append(label)
    return bad[:4]
