"""Gemini: оцінює важливість і пише готові пости + текст для картинки. Один запит на запуск."""
import json
import re
import time
import urllib.error
import urllib.request

from . import config

LAST_MODEL = ""

PROMPT = """You are the news desk for the X account {handle}: fast crypto + macro news in English.
Today is {today} (UTC). Below are fresh news clusters. Each cluster = one story seen in one or more sources.

For EACH cluster return an object. Rules:
- importance 1-10 for a crypto/markets audience on X. 9-10: market-moving now (big liquidations, major hack,
  Fed/central bank decision, Trump statement moving markets, ETF approval, exchange collapse, big price level break).
  7-8: clearly newsworthy (listings/delistings on big exchanges, regulation, big company buys BTC, gold/oil record).
  1-6: routine, opinion, price predictions, sponsored, old, duplicate, local news, how-to, podcasts.
- category: one of crypto, macro, hack, liquidations, regulation, geopolitics, markets.
- post_wg: ONE sentence in the Watcher Guru style. Start with "JUST IN:" (or "BREAKING:" only for importance 10).
  Add a country flag emoji after the colon when a country/government/central bank is the subject (🇺🇸 🇨🇳 🇪🇺 🇯🇵 🇬🇧 🇷🇺 🇺🇦 🇮🇷 etc).
  Write money in full digits with commas ($115,000,000 not $115M). Quotes in "double quotes" if someone said it.
  Max 220 characters. No hashtags, no links, no emojis except one flag.
- post_human: alternative post for the same story, lowercase, conversational, a twist: irony, a counted number,
  a contrast or a deadpan joke, then the fact. Max 240 characters. Must not sound like a news agency.
- headline: max 7 words for an image card, Title Case, no emoji.
- subline: max 14 words, the key context for the image card.
- stats: up to 3 objects {{"value": "...", "label": "..."}} ONLY with numbers that literally appear in the cluster text
  (value max 9 chars like "$115M", "-8.4%", "$47,000"; label max 4 words). Empty list if none.
- takeaway: max 9 words, a dry one-line conclusion for the bottom of the card, no question.
- card: data for an infographic card in the Watcher Guru style. Object with:
  subject (1-3 words, e.g. "Bitcoin", "Federal Reserve", "Crypto Market", "Gold"),
  value (the single most striking number from the text, compact: "$191M", "$47,000", "-12%", "3.75%"; "" if none),
  value_label (what the value is, max 6 words), side_value (second number from the text or ""),
  side_label (max 4 words), mood ("up" if good for prices/holders, "down" if losses/hack/liquidations/falls, else "neutral"),
  coin (CoinGecko id if the story is mainly about one coin's price: "bitcoin", "ethereum", "solana", "ripple",
  "binancecoin", "dogecoin", "cardano"; else "").
  Numbers must literally come from the cluster text.
- visual: which picture template fits THIS story best, object with "type" and its fields. Pick honestly by content:
  "price" = story is mainly one coin's price move (set card.coin);
  "quote" = a named person said something notable: "quote" = their words exactly as in the text (max 120 chars),
            "speaker" = name + short role, e.g. "Jerome Powell, Fed Chair";
  "alert" = hack, exploit, theft, liquidations, crash, bankruptcy (big loss number goes to card.value);
  "change" = a number moved from A to B (rate decision, inflation print, forecast revision): "before", "after"
            (compact, e.g. "4.00%", "3.75%"), both literally from the text;
  "geo" = governments/countries: deals, sanctions, tariffs, wars, elections: "countries" = up to 3 ISO2 codes
          (US, CN, EU, UA, RU, GB, JP, DE, FR, IT, PL, CH, NL ...);
  "listing" = exchange lists/delists/launches a token: "exchange", "ticker" (without $), "action" ("LISTING",
              "DELISTING" or "LAUNCH");
  "number" = one striking number is the point (card.value);
  "headline" = none of the above.
  Example: {{"type": "quote", "quote": "...", "speaker": "..."}}. Use only facts from the cluster text.
- photo_query: 2-4 English words to find a fitting STOCK PHOTO on Pexels for this story. Describe a generic,
  photographable scene or object, never a person's name and never a logo/brand: e.g. "bitcoin coin gold",
  "stock market screen", "federal reserve building", "white house washington", "oil rig sea", "hacker dark room",
  "gold bars", "trading charts monitor", "container ship port", "parliament building", "city skyline night".
- place: short tag shown next to "JUST IN" on the card: country or market, e.g. "United States", "Crypto market", "Binance", "Global markets", max 20 chars.

HARD RULES for every text: use only facts present in the cluster text, never invent numbers, names or dates.
Never end with a question. Never use the long dash character. No investment advice, no "buy"/"sell" calls.
If the cluster text is too vague to write a factual post, give importance <= 4.
If several clusters describe the SAME story (same event, same statement), keep only the best one and give the others importance 1.

Return JSON: {{"items": [{{"id": <cluster id>, "importance": int, "category": str, "post_wg": str,
"post_human": str, "headline": str, "subline": str, "stats": [], "takeaway": str, "place": str, "card": {{}}, "visual": {{}}, "photo_query": str}}]}}

CLUSTERS:
{clusters}
"""


def _call(model, prompt):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = json.dumps({
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "maxOutputTokens": 16384},
    }).encode()
    req = urllib.request.Request(url, data=body, headers={
        "Content-Type": "application/json", "x-goog-api-key": config.GEMINI_API_KEY})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.loads(r.read())
    text = data["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(text)


def analyze(clusters):
    global LAST_MODEL
    blocks = []
    for idx, cl in enumerate(clusters):
        lines = [f"[cluster {idx}] sources: {', '.join(cl['sources'])}"]
        for it in cl["items"][:6]:
            s = f"- ({it['source']}) {it['title']}"
            if it.get("summary"):
                s += f" | {it['summary'][:220]}"
            lines.append(s)
        blocks.append("\n".join(lines))
    prompt = PROMPT.format(handle=config.HANDLE, today=time.strftime("%Y-%m-%d %H:%M", time.gmtime()),
                           clusters="\n\n".join(blocks))
    last = None
    for model in config.GEMINI_MODELS:
        for attempt in range(3):
            try:
                res = _call(model, prompt)
                print(f"[ai] model {model} ok")
                LAST_MODEL = model
                return {int(x["id"]): x for x in res.get("items", []) if str(x.get("id", "")).isdigit()}
            except urllib.error.HTTPError as e:
                last = f"{model}: HTTP {e.code} {e.read()[:300]!r}"
                print("[ai fail]", last)
                if e.code in (404, 400, 429):
                    break          # моделі нема або вичерпано ліміт: одразу наступна модель
                time.sleep((10, 25, 0)[attempt])  # 5xx (перевантаження Google): чекаємо й пробуємо ще
            except Exception as e:
                last = f"{model}: {type(e).__name__} {str(e)[:300]}"
                print("[ai fail]", last)
                break              # таймаут/обрив: не чекаємо вдруге, пробуємо іншу модель
    # Запасні ШІ (OpenAI-сумісний формат), якщо додано ключі
    for name, url, key, model in (
        ("groq", "https://api.groq.com/openai/v1/chat/completions", config.GROQ_API_KEY, config.GROQ_MODEL),
        ("openrouter", "https://openrouter.ai/api/v1/chat/completions", config.OPENROUTER_API_KEY,
         config.OPENROUTER_MODEL),
    ):
        if not key:
            continue
        try:
            res = _call_openai(url, key, model, prompt)
            print(f"[ai] fallback {name}:{model} ok")
            LAST_MODEL = f"{name}: {model}"
            return {int(x["id"]): x for x in res.get("items", []) if str(x.get("id", "")).isdigit()}
        except urllib.error.HTTPError as e:
            last = f"{name}: HTTP {e.code} {e.read()[:300]!r}"
            print("[ai fail]", last)
        except Exception as e:
            last = f"{name}: {type(e).__name__} {str(e)[:300]}"
            print("[ai fail]", last)
    raise RuntimeError(f"ШІ недоступний: {last}")


def _call_openai(url, key, model, prompt):
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "response_format": {"type": "json_object"},
        "max_tokens": 8000,
    }).encode()
    req = urllib.request.Request(url, data=body, headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {key}",
        "HTTP-Referer": "https://github.com/news-radar", "X-Title": "news-radar"})
    with urllib.request.urlopen(req, timeout=90) as r:
        data = json.loads(r.read())
    text = data["choices"][0]["message"]["content"].strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    return json.loads(text[text.find("{"):text.rfind("}") + 1])


def clean_text(s, limit):
    s = (s or "").replace(" — ", ", ").replace("—", ", ").replace(" – ", ", ").replace("–", "-").strip()
    while s.endswith("?"):
        s = s[:-1].rstrip() + "."
    return s[:limit]
