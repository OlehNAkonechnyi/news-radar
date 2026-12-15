"""Календар важливих подій: офіційний розклад BLS (CPI, NFP, PPI, JOLTS) + власний events.json.
Радар надсилає нагадування за ~EVENT_ALERT_MIN хв до події, лише раз на подію."""
import json
import os
import re
import urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

BLS_ICS = "https://www.bls.gov/schedule/news_release/bls.ics"
IMPORTANT = re.compile(r"consumer price|employment situation|producer price|job openings|"
                       r"employment cost|personal income|gross domestic", re.I)
SHORT = [("consumer price", "CPI (інфляція США)"), ("employment situation", "NFP (зайнятість США)"),
         ("producer price", "PPI (ціни виробників США)"), ("job openings", "JOLTS (вакансії США)"),
         ("employment cost", "ECI (вартість праці США)")]


def _short(title):
    for k, v in SHORT:
        if k in title.lower():
            return v
    return title


def parse_ics(raw, now):
    text = re.sub(r"\r?\n[ \t]", "", raw.decode("utf-8", errors="replace"))
    out = []
    for block in re.findall(r"BEGIN:VEVENT\r?\n([\s\S]*?)END:VEVENT", text):
        f = {}
        for line in block.splitlines():
            k, sep, v = line.partition(":")
            if sep:
                f[k.split(";")[0]] = (k, v.strip())
        title = f.get("SUMMARY", ("", ""))[1].replace("\\,", ",")
        if not IMPORTANT.search(title):
            continue
        k, v = f.get("DTSTART", ("", ""))
        try:
            if v.endswith("Z"):
                d = datetime.strptime(v, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
            elif "TZID=" in k:
                tz = k.split("TZID=", 1)[1].split(";")[0].strip('"')
                d = datetime.strptime(v, "%Y%m%dT%H%M%S").replace(tzinfo=ZoneInfo(tz))
            else:
                continue
        except (ValueError, KeyError):
            continue
        ts = d.timestamp()
        if -3600 < ts - now < 3 * 86400:
            out.append({"id": f"bls-{f.get('UID', ('', ''))[1]}-{int(ts)}", "title": _short(title), "ts": ts})
    return out


def upcoming(now):
    rows = []
    try:
        req = urllib.request.Request(BLS_ICS, headers={"User-Agent": "Mozilla/5.0 (news-radar)"})
        with urllib.request.urlopen(req, timeout=15) as r:
            rows = parse_ics(r.read(), now)
    except Exception as e:
        print("[calendar] BLS:", type(e).__name__, str(e)[:120])
    if os.path.exists("events.json"):   # [{"id","title","time":"2027-01-28T14:00:00-05:00"}]
        try:
            for ev in json.load(open("events.json", encoding="utf-8")):
                d = datetime.fromisoformat(ev["time"].replace("Z", "+00:00"))
                if d.tzinfo:
                    rows.append({"id": ev["id"], "title": ev["title"], "ts": d.timestamp()})
        except Exception as e:
            print("[calendar] events.json:", type(e).__name__, e)
    return sorted(rows, key=lambda x: x["ts"])


def warsaw(ts):
    return datetime.fromtimestamp(ts, ZoneInfo("Europe/Warsaw")).strftime("%H:%M")
