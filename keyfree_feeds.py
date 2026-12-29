import csv
import io
import json
import re
import zipfile
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree

IST = timezone(timedelta(hours=5, minutes=30), "IST")
NSE = "https://www.nseindia.com/api/"
CALENDAR = "https://api.upstox.com/v2/market/holidays"


def read(url):
    request = Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "*/*"})
    with urlopen(request, timeout=12) as response:
        return response.read()


def optional(function, *args):
    try:
        return function(*args)
    except (OSError, ValueError, TypeError, KeyError, IndexError, ElementTree.ParseError,
            zipfile.BadZipFile, EOFError) as error:
        print(f"{function.__name__}: {type(error).__name__}")
        return None


def chart(symbol, cutoff, indian):
    url = "https://query1.finance.yahoo.com/v8/finance/chart/" + quote(symbol)
    data = json.loads(read(url + "?range=3mo&interval=1d"))["chart"]["result"][0]
    q = data["indicators"]["quote"][0]
    rows = []
    for ts, high, low, close in zip(data["timestamp"], q["high"], q["low"], q["close"]):
        instant = datetime.fromtimestamp(ts, IST)
        # Daily bars can contain values observed after the morning cutoff.
        # Use completed bars only, including for global markets.
        if instant >= cutoff or None in (high, low, close):
            continue
        if indian and instant.date() >= cutoff.date():
            continue
        if not indian and ts == data["timestamp"][-1] and data["meta"]["regularMarketTime"] > cutoff.timestamp():
            continue
        rows.append((instant.date(), high, low, close))
    return rows


def holidays():
    rows = json.loads(read(CALENDAR))["data"]
    if not rows:
        raise ValueError("No calendar")
    return {r["date"]: r for r in rows}


def trading_day(day, calendar, exchange):
    entry = (calendar or {}).get(day.isoformat(), {})
    if any(x["exchange"] == exchange for x in entry.get("open_exchanges", [])):
        return True
    return day.weekday() < 5 and exchange not in entry.get("closed_exchanges", [])


def flows(cutoff):
    result = []
    for row in json.loads(read(NSE + "fiidiiTradeReact")):
        day = datetime.strptime(row["date"], "%d-%b-%Y").date()
        if day < cutoff.date():
            result.append((row["category"], day, float(str(row["netValue"]).replace(",", ""))))
    return result


def filings(cutoff):
    endpoint = NSE + "corporate-announcements?index=equities"
    entries = []
    for row in json.loads(read(endpoint)):
        stamp = datetime.strptime(row["an_dt"], "%d-%b-%Y %H:%M:%S").replace(tzinfo=IST)
        if not cutoff - timedelta(hours=24) <= stamp <= cutoff:
            continue
        text = (row.get("desc", "") + " " + (row.get("attchmntText") or "")).lower()
        for pattern, en, ta in (
            ("trading window", "trading-window notice", "வர்த்தகச் சாளர அறிவிப்பு"),
            ("substantial acquisition|takeovers regulations", "SAST disclosure", "கையகப்படுத்தல் விதிமுறை அறிவிப்பு"),
            ("insider trading", "PIT disclosure", "உள்நபர் வர்த்தக விதிமுறை அறிவிப்பு"),
            ("financial results", "results filing", "நிதிநிலை அறிக்கை"),
            ("acquisition|order win|award of order", "deal/order filing", "ஒப்பந்த அறிவிப்பு"),
        ):
            if re.search(pattern, text):
                entries.append((stamp, row["symbol"], en, ta, row.get("attchmntFile") or endpoint))
                break
    return sorted(entries, reverse=True)


def large_deals(cutoff):
    data = json.loads(read(NSE + "snapshot-capital-market-largedeal"))
    result = []
    for key in ("BULK_DEALS_DATA", "BLOCK_DEALS_DATA"):
        sizes = []
        for row in data.get(key, []):
            day = datetime.strptime(row["date"], "%d-%b-%Y").date()
            if day < cutoff.date():
                value = float(row["qty"]) * float(row["watp"]) / 1e7
                sizes.append((day, value, row["symbol"], row["buySell"]))
        if sizes:
            result.append((key, *max(sizes)))
    return result


MONEYCONTROL = "https://www.moneycontrol.com/live-index/gift-nifty"


def moneycontrol_quote(page, observed):
    script = re.search(r'__NEXT_DATA__[^>]*>(.*?)</script>', page, re.S)
    if not script:
        return None
    props = json.loads(script.group(1))["props"]["pageProps"]
    row = props["consumptionData"]["stockData"]
    if row["stkexchg"].strip().upper() != "GIFT NIFTY":
        return None
    stamp = datetime.strptime(row["lastupd"], "%d %b, %Y %H:%M").replace(tzinfo=IST)
    if not timedelta(0) <= observed - stamp <= timedelta(minutes=15):
        return None
    last, previous, opening, high, low = (
        float(str(row[key]).replace(",", ""))
        for key in ("lastprice", "prevclose", "open", "high", "low")
    )
    if not (0 < low <= last <= high and low <= opening <= high and previous > 0):
        return None
    return stamp, last, (last-previous)*100/previous, (previous, opening, high, low)


def live_gift():
    page = read(MONEYCONTROL).decode("utf-8")
    return moneycontrol_quote(page, datetime.now(IST))


def gift(cutoff):
    payload = json.loads(read(NSE + "marketStatus"))
    rows = payload.get("giftnifty") or payload.get("giftNifty") or []
    for row in rows if isinstance(rows, list) else [rows]:
        if "NIFTY" not in str(row.get("SYMBOL", "")).upper():
            continue
        for fmt in ("%d-%b-%Y %H:%M:%S", "%d-%b-%Y %H:%M", "%Y-%m-%d %H:%M:%S"):
            try:
                stamp = datetime.strptime(row["TIMESTMP"], fmt).replace(tzinfo=IST)
                break
            except ValueError:
                continue
        else:
            continue
        if timedelta(0) <= cutoff - stamp <= timedelta(minutes=15):
            return stamp, float(row["LASTPRICE"]), float(row["PERCHANGE"]), None


def option_levels(exchange, day, today):
    if exchange == "NSE":
        url = f"https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_{day:%Y%m%d}_F_0000.csv.zip"
        with zipfile.ZipFile(io.BytesIO(read(url))) as archive:
            raw = archive.read(next(name for name in archive.namelist() if name.lower().endswith(".csv")))
    else:
        url = f"https://www.bseindia.com/download/BhavCopy/Derivative/BhavCopy_BSE_FO_0_0_0_{day:%Y%m%d}_F_0000.CSV"
        raw = read(url)
    chains = {}
    for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        symbol, side = r["TckrSymb"].strip(), r["OptnTp"].strip()
        if symbol not in ("NIFTY", "BANKNIFTY", "SENSEX") or side not in ("CE", "PE"):
            continue
        expiry = r["XpryDt"].strip()
        if expiry < str(today):
            continue
        chain = chains.setdefault(symbol, {}).setdefault(expiry, {})
        strike = float(r["StrkPric"])
        chain.setdefault(strike, {})[side] = float(r["OpnIntrst"] or 0)
    result = {}
    for symbol, expiries in chains.items():
        expiry = min(expiries)
        strikes = expiries[expiry]
        calls = {s: v.get("CE", 0) for s, v in strikes.items()}
        puts = {s: v.get("PE", 0) for s, v in strikes.items()}
        if not sum(calls.values()) or not sum(puts.values()):
            continue
        pain = min(strikes, key=lambda s: sum(max(s-k, 0)*calls[k] + max(k-s, 0)*puts[k] for k in strikes))
        result[symbol] = (expiry, max(calls, key=calls.get), max(puts, key=puts.get), pain,
                          sum(puts.values()) / sum(calls.values()))
    return result, url


TOPICS = [
    ("US policy & bonds", "அமெரிக்கா", "US Treasury OR Federal Reserve OR White House economy", "அமெரிக்கா பொருளாதாரம் OR ஃபெடரல்"),
    ("Iran & US", "ஈரான்–அமெரிக்கா", "Iran US talks OR sanctions OR conflict", "ஈரான் அமெரிக்கா"),
    ("Russia & Ukraine", "ரஷ்யா–உக்ரைன்", "Russia Ukraine war", "ரஷ்யா உக்ரைன்"),
    ("Global economy", "உலகப் பொருளாதாரம்", "global markets OR oil prices OR trade tariffs", "கச்சா எண்ணெய் OR உலக பொருளாதாரம்"),
    ("Deals & disclosures", "பரிவர்த்தனைகள்", "India SEBI insider trading OR SAST OR bulk deal OR block deal", "செபி OR மொத்த பங்கு விற்பனை"),
    ("Global trade", "சர்வதேச வர்த்தகம்", "trade sanctions OR trade agreement OR insider disclosure", "வர்த்தக ஒப்பந்தம் OR பொருளாதார தடை"),
    ("Companies", "நிறுவனங்கள்", "India Nifty company earnings OR acquisition OR order win", "இந்திய நிறுவனம் காலாண்டு லாபம் OR ஒப்பந்தம்"),
    ("Opening cues", "தொடக்கக் குறிப்புகள்", '"GIFT Nifty" pre market India', "கிஃப்ட் நிஃப்டி OR இந்திய பங்குச்சந்தை"),
]


def publisher_news(url, cutoff):
    root = ElementTree.fromstring(read(url))
    publisher = root.findtext("./channel/title", "Publisher")
    reports = []
    for item in root.findall("./channel/item"):
        stamp = parsedate_to_datetime(item.findtext("pubDate")).astimezone(IST)
        if not cutoff - timedelta(hours=24) <= stamp <= cutoff:
            continue
        url = item.findtext("link", "")
        detail = re.sub("<[^>]*>", " ", item.findtext("description", "")).strip()
        if url.startswith("https://") and len(detail) > 50:
            reports.append((stamp, item.findtext("title", "") + ". " + detail[:550], publisher, url))
    return reports


def headline(query, language, cutoff):
    params = urlencode({"q": query + " when:2d", "hl": language, "gl": "IN", "ceid": "IN:" + language})
    root = ElementTree.fromstring(read("https://news.google.com/rss/search?" + params))
    candidates = []
    for item in root.findall("./channel/item"):
        stamp = parsedate_to_datetime(item.findtext("pubDate")).astimezone(IST)
        if not cutoff - timedelta(hours=24) <= stamp <= cutoff:
            continue
        title = item.findtext("title", "").rsplit(" - ", 1)[0].strip()
        if not title or (language == "ta" and not re.search("[\u0b80-\u0bff]", title)):
            continue
        if len(title.split()) < 4 or re.search("stock price|live quotes|share price today|\brewind\b", title, re.I):
            continue
        keywords = [word.strip('"').casefold() for word in query.split()
                    if len(word.strip('"')) > 2 and word.lower() not in ("india", "company", "indian")]
        if not any(word in title.casefold() for word in keywords):
            continue
        source = item.findtext("source", "")
        if title and source and item.findtext("link", "").startswith("https://"):
            candidates.append((stamp, title, source, item.findtext("link")))
    return max(candidates, default=None)
