"""Один запуск: зібрати → згрупувати → оцінити → картинка → Telegram. Стан у state/state.json."""
import html
import json
import os
import sys
import time

from . import ai, calendar, cards, cluster, commands, config, facts, image, market, photos, sources, telegram

STATE = os.path.join("state", "state.json")
KEEP_SEEN_H = 48      # скільки пам'ятати переглянуті новини
KEEP_POOL_H = 6       # вікно, в якому рахуємо незалежні джерела
KEEP_SENT_H = 18      # не повторювати той самий сюжет


def load_state():
    try:
        with open(STATE) as f:
            return json.load(f)
    except Exception:
        return {"seen": {}, "pool": [], "sent": [], "bootstrapped": False}


def save_state(st):
    os.makedirs("state", exist_ok=True)
    now = time.time()
    st["seen"] = {k: v for k, v in st["seen"].items() if now - v < KEEP_SEEN_H * 3600}
    st["pool"] = [p for p in st["pool"] if now - p["ts"] < KEEP_POOL_H * 3600][-1500:]
    st["sent"] = [s for s in st["sent"] if now - s["ts"] < KEEP_SENT_H * 3600]
    st["photos"] = [p for p in st.get("photos", []) if now - p["ts"] < 7 * 86400]  # фото не повторюємо тиждень
    with open(STATE, "w") as f:
        json.dump(st, f, ensure_ascii=False)


def same_story(a, b):
    ta, tb = cluster.tokens(a) - {"just", "breaking"}, cluster.tokens(b) - {"just", "breaking"}
    if not ta or not tb:
        return False
    inter = len(ta & tb)
    small = min(len(ta), len(tb))
    return inter / len(ta | tb) >= 0.3 or inter / small >= 0.55 or (inter >= 3 and inter / small >= 0.35)


def e(s):
    return html.escape(s or "", quote=False)


def ago(ts):
    m = max(0, int((time.time() - ts) / 60))
    return f"{m} хв тому" if m < 60 else f"{m // 60} год {m % 60} хв тому"


def caption_for(res, cl):
    n = len(cl["sources"])
    if n >= 2 and cl["trusted"]:
        check = f"✅ підтверджено: {n} джерела"
    elif n >= 2:
        check = f"🟡 {n} джерела, але невідомі сайти, перевір"
    else:
        check = "⚠️ поки 1 джерело, перевір перед постом"
    bad = facts.unsupported(res, cl)
    if bad:
        check += "\n❗ Цифр немає в джерелах: " + ", ".join(bad) + " — звір перед постом"
    imp = int(res.get("importance", 0))
    fire = "🚨" if imp >= 9 else "🔴" if imp >= 8 else "🟠"
    wg = ai.clean_text(res.get("post_wg"), 240)
    hu = ai.clean_text(res.get("post_human"), 260)
    links, used = [], set()
    for it in cl["items"]:
        key = cluster.source_key(it["source"])
        if key in used or not it["url"]:
            continue
        used.add(key)
        links.append(f'<a href="{e(it["url"])}">{e(it["source"])}</a>')
        if len(links) == 4:
            break
    text = (f"{fire} <b>{imp}/10 · {e(res.get('category', ''))}</b> · {ago(cl['first_ts'])}\n{check}\n\n"
            f"<b>Watcher Guru стиль</b> ({len(wg)} симв.):\n<code>{e(wg)}</code>\n\n"
            f"<b>Людський варіант</b> ({len(hu)} симв.):\n<code>{e(hu)}</code>\n\n"
            f"Джерела: {' · '.join(links)}")
    if len(text) > 1000:  # ліміт підпису Telegram 1024
        text = text.replace(f"\n\n<b>Людський варіант</b> ({len(hu)} симв.):\n<code>{e(hu)}</code>", "")
    return text


def run_check():
    """Перевірка без ключів: які джерела відповідають, як групуються новини, чи малюється картинка."""
    items, errors = sources.collect()
    print("=== ДЖЕРЕЛА (скільки записів віддала кожна стрічка) ===")
    for name, n in sorted(sources.collect.stats.items()):
        print(f"  {name:<20} отримано {n}")
    for err in errors:
        print("  [ПОМИЛКА]", err)
    rel = [i for i in items if cluster.relevant(i)]
    print(f"=== свіжих: {len(items)}, релевантних: {len(rel)} ===")
    clusters = cluster.build_clusters(rel)
    clusters.sort(key=lambda c: (2 * len(c["trusted"]) + len(c["sources"]), c["first_ts"]), reverse=True)
    for cl in clusters[:15]:
        print(f"  [{len(cl['sources'])} джер., {len(cl['trusted'])} відомих] {cl['items'][0]['title'][:110]}  <- {', '.join(cl['sources'][:4])}")
    os.makedirs("check", exist_ok=True)
    top = clusters[0]["items"][0]["title"] if clusters else "Radar Check Card"
    image.render_news("check/news_card.png", text=top, place="check", sources="radar test", handle=config.HANDLE)
    image.render("check/sample_card.png", category="crypto", place="CHECK", headline=top[:70],
                 subline="Test render from GitHub Actions: fonts, layout, colors",
                 stats=[{"value": str(len(items)), "label": "fresh items"},
                        {"value": str(len(clusters)), "label": "stories"},
                        {"value": str(len(errors)), "label": "source errors"}],
                 takeaway="if you can read this, rendering works.", handle=config.HANDLE)
    print("=== картинки: check/news_card.png і check/sample_card.png (артефакт запуску) ===")
    print("Секрети:", "TELEGRAM_TOKEN" + (" ✅" if config.TELEGRAM_TOKEN else " ❌"),
          "| GEMINI_API_KEY" + (" ✅" if config.GEMINI_API_KEY else " ❌"),
          "| TELEGRAM_CHAT_ID" + (" ✅" if config.TELEGRAM_CHAT_ID else " (не обов'язково, знайду сам)"))


def event_alerts(st):
    """Ранковий список подій на сьогодні + нагадування за ~40 хв до кожної."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    now = time.time()
    tz = ZoneInfo("Europe/Warsaw")
    today = datetime.now(tz).date().isoformat()
    events = calendar.upcoming(now)
    alerted = {k: v for k, v in st.get("alerted", {}).items() if now - v < 3 * 86400}
    todays = [ev for ev in events if datetime.fromtimestamp(ev["ts"], tz).date().isoformat() == today
              and ev["ts"] > now]
    if todays and st.get("agenda_day") != today:
        lines = "\n".join(f"• {calendar.warsaw(ev['ts'])} — {e(ev['title'])}" for ev in todays)
        telegram.send_text(f"📅 <b>Сьогодні важливі дані</b> (час Варшави):\n{lines}\n\n"
                           "Нагадаю перед кожною. Перші пости з цифрою зазвичай збирають найбільше переглядів.")
        st["agenda_day"] = today
    for ev in events:
        left = ev["ts"] - now
        if 0 < left <= config.EVENT_ALERT_MIN * 60 and ev["id"] not in alerted:
            telegram.send_text(f"⏰ <b>Через {int(left // 60)} хв</b> ({calendar.warsaw(ev['ts'])}): "
                               f"{e(ev['title'])}\nПідготуй шаблон поста, цифра вийде о {calendar.warsaw(ev['ts'])}.")
            alerted[ev["id"]] = now
            print("[event]", ev["title"])
    st["alerted"] = alerted


def run():
    if config.CHECK:
        return run_check()
    if not (config.TELEGRAM_TOKEN and config.GEMINI_API_KEY) and not config.DRY_RUN:
        print("Немає секретів TELEGRAM_TOKEN / GEMINI_API_KEY, чекаю налаштування")
        return

    st = load_state()
    auto_chat = False
    if not config.DRY_RUN:
        chat = config.TELEGRAM_CHAT_ID or st.get("chat_id")
        if not chat:
            chat = telegram.find_owner_chat()
            auto_chat = bool(chat)
        if not chat:
            print("Бот ще не знає, куди писати: напиши своєму боту /start")
            return
        config.TELEGRAM_CHAT_ID = st["chat_id"] = chat
    if commands.paused() and os.environ.get("FORCE") != "1":
        print("[pause] на паузі, пропускаю прохід")
        return
    st["last_run"] = time.time()
    if not config.DRY_RUN:
        try:
            event_alerts(st)
        except Exception as ex:
            print("[calendar]", type(ex).__name__, ex)
    items, errors = sources.collect()
    for err in errors:
        print("[source error]", err)
    items = [i for i in items if cluster.relevant(i)]
    new_ids = {i["id"] for i in items if i["id"] not in st["seen"]}
    print(f"[collect] relevant fresh: {len(items)}, new: {len(new_ids)}")

    now = time.time()
    for i in items:
        st["seen"].setdefault(i["id"], now)

    # Перший запуск: лише запам'ятовуємо, щоб не засипати старими новинами
    if not st.get("bootstrapped"):
        st["bootstrapped"] = True
        st["pool"] = [{k: i[k] for k in ("id", "title", "source", "url", "ts")} for i in items]
        save_state(st)
        print("[bootstrap] state saved, nothing sent")
        if not config.DRY_RUN:
            telegram.send_text("📡 Радар запущено. З 10:00 до 18:00 кожні 30 хв шлю 3–4 головні новини."
                               + ("\nЧат знайдено автоматично за /start." if auto_chat else ""))
        return

    # пул за останні години: новини з попередніх запусків теж рахуються як джерела
    pool = {p["id"]: dict(p, summary="") for p in st["pool"]}
    for i in items:
        pool[i["id"]] = i
    clusters = cluster.build_clusters(list(pool.values()))

    # 1) оновлення: сюжет, що прийшов з 1 джерелом, отримав друге
    for s in st["sent"]:
        if s.get("n", 0) >= 2:
            continue
        for cl in clusters:
            if cluster.matches_text(cl, s["title"]) and len(cl["sources"]) >= 2 and cl["trusted"]:
                s["n"] = len(cl["sources"])
                # окремих повідомлень «Підтверджено другим джерелом» не шлемо (користувач не хоче)
                print("[confirm]", s["title"][:80])
                break

    # 2) нові сюжети
    cand = []
    for cl in clusters:
        if not any(i["id"] in new_ids for i in cl["items"]):
            continue
        if any(cluster.matches_text(cl, s["title"]) for s in st["sent"]):
            continue
        cand.append(cl)
    cand.sort(key=lambda c: (2 * len(c["trusted"]) + len(c["sources"]), c["first_ts"]), reverse=True)
    cand = cand[: config.MAX_AI_CANDIDATES]
    print(f"[cluster] candidates: {len(cand)}")

    if cand:
        try:
            results = ai.analyze(cand)
            st["last_ai"] = ai.LAST_MODEL
        except Exception as err:
            # Gemini недоступний: все одно шлемо 3 найпідтвердженіші новини з заголовком джерела,
            # щоб порція не пропала. Текст поста тоді треба допрацювати вручну.
            print("[ai down]", str(err)[:300])
            st["last_ai"] = "недоступний (аварійний режим)"
            results = {}
            for idx, cl in enumerate(cand[:config.MIN_SEND_PER_RUN]):
                title = cl["items"][0]["title"].strip()
                words = [w for w in cluster.tokens(title) if len(w) > 3][:3]
                results[idx] = {"importance": config.MIN_SCORE, "category": "raw",
                                "post_wg": "JUST IN: " + title, "post_human": title + " (ШІ недоступний, перепиши)",
                                "visual": {"type": "headline"}, "card": {}, "place": "",
                                "photo_query": " ".join(words)}
        picked = []
        for idx, cl in enumerate(cand):
            r = results.get(idx)
            if r and int(r.get("importance", 0)) >= config.FILL_SCORE and r.get("post_wg"):
                picked.append((int(r["importance"]), idx, r, cl))
            elif r:
                print(f"[skip {r.get('importance')}] {cl['items'][0]['title'][:90]}")
        picked.sort(key=lambda x: (-x[0], x[1]))
        # сильні (≥MIN_SCORE) завжди; слабші лише щоб добрати до MIN_SEND_PER_RUN
        strong = [p for p in picked if p[0] >= config.MIN_SCORE]
        picked = strong + [p for p in picked if p[0] < config.MIN_SCORE][: max(0, config.MIN_SEND_PER_RUN - len(strong))]
        # той самий сюжет різними словами: порівнюємо готові пости між собою й з уже надісланими
        done_posts = [s.get("post", "") for s in st["sent"] if s.get("post")]
        uniq = []
        for p in picked:
            post = p[2].get("post_wg", "")
            dup = any(same_story(post, d) for d in done_posts)
            done_posts.append(post)
            if dup:
                print(f"[dup] {post[:90]}")
                continue
            uniq.append(p)
        for imp, idx, r, cl in uniq[: config.MAX_SEND_PER_RUN]:
            title = cl["items"][0]["title"]
            png = f"card_{idx}.png"
            src_names = []
            for it in cl["items"]:
                n = it["source"].replace("TG @", "")
                if n not in src_names and n != "Google News":
                    src_names.append(n)
            if config.IMAGE_STYLE == "auto":
                card = r.get("card") or {}
                series, pv, pl, change, mood = None, "", "", "", card.get("mood", "neutral")
                if (r.get("visual") or {}).get("type") == "price":
                    m = market.coin_24h(card.get("coin", ""))
                    if m:
                        series, price, ch = m
                        change = f"{ch:+.1f}%"
                        if not card.get("value"):
                            pv, pl = market.fmt_price(price), f"{card.get('subject', '')} price, last 24h"
                        if mood == "neutral":
                            mood = "up" if ch >= 0 else "down"
                photo = None
                if (r.get("visual") or {}).get("type") != "price":   # для ціни лишаємо графік
                    used = [u["id"] for u in st.get("photos", [])]
                    found = photos.find(r.get("photo_query", ""), avoid=used, seed=cards._seed(title))
                    if found:
                        img_, pid, author = found
                        photo = (img_, author)
                        st.setdefault("photos", []).append({"id": pid, "ts": time.time()})
                        print(f"[photo] {pid} '{r.get('photo_query')}' by {author}")
                kind = cards.render_auto(png, r, photo=photo, series=series, price_value=pv, price_label=pl,
                                         change=change if (pv or card.get("value", "")).startswith("$") else "",
                                         mood=mood, sources=", ".join(src_names[:3]), handle=config.HANDLE,
                                         tag="BREAKING" if imp >= 10 else "JUST IN")
                print(f"[card] {kind}")
            elif config.IMAGE_STYLE == "wg":
                card = r.get("card") or {}
                value, change, label = card.get("value", ""), "", card.get("value_label", "")
                mood = card.get("mood", "neutral")
                series = None
                m = market.coin_24h(card.get("coin", ""))
                if m:
                    series, price, ch = m
                    change = f"{ch:+.1f}%"
                    if not value:
                        value, label = market.fmt_price(price), f"{card.get('subject', '')} price, last 24h"
                    if mood == "neutral":
                        mood = "up" if ch >= 0 else "down"
                image.render_wg(png, subject=card.get("subject") or r.get("place") or "Markets",
                                value=value, label=label, change=change if m and value.startswith("$") else "",
                                side_value=card.get("side_value", ""), side_label=card.get("side_label", ""),
                                mood=mood, series=series,
                                headline=ai.clean_text(r.get("post_wg"), 240).replace("JUST IN: ", "").replace("BREAKING: ", ""),
                                sources=", ".join(src_names[:3]), handle=config.HANDLE,
                                tag="BREAKING" if imp >= 10 else "JUST IN")
            elif config.IMAGE_STYLE == "news":
                image.render_news(png, text=ai.clean_text(r.get("post_wg"), 240),
                                  label="BREAKING" if imp >= 10 else "JUST IN",
                                  place=r.get("place") or "", sources=", ".join(src_names[:3]),
                                  handle=config.HANDLE, category=r.get("category", "crypto"))
            else:
                image.render(png, category=r.get("category", "crypto"), place=r.get("place") or "GLOBAL",
                             headline=ai.clean_text(r.get("headline"), 80),
                             subline=ai.clean_text(r.get("subline"), 120),
                             stats=r.get("stats") or [], takeaway=ai.clean_text(r.get("takeaway"), 70),
                             handle=config.HANDLE, breaking=imp >= 10)
            cap = caption_for(r, cl)
            msg_id = None
            if config.DRY_RUN:
                print("[dry]", cap.replace("\n", " | ")[:400])
            else:
                resp = telegram.send_photo(png, cap)
                msg_id = resp.get("result", {}).get("message_id")
            st["sent"].append({"title": title, "ts": time.time(), "n": len(cl["sources"]), "msg_id": msg_id,
                               "post": r.get("post_wg", "")})
            print(f"[sent {imp}] {title[:90]}")

    st["pool"] = [{k: i[k] for k in ("id", "title", "source", "url", "ts")} for i in pool.values()]
    save_state(st)


if __name__ == "__main__":
    run()
