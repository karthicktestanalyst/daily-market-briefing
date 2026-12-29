from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta
from statistics import mean
import re
from keyfree_feeds import MONEYCONTROL, live_gift, publisher_news
from editorial import news_notes

from keyfree_feeds import (CALENDAR, IST, NSE, TOPICS, chart, filings, flows, gift, headline,
                           holidays, large_deals, option_levels, optional, trading_day)

INDICES = [
    ("^NSEI", "NIFTY", "Nifty 50", "நிஃப்டி 50", "NSE", "നിഫ്റ്റി 50"),
    ("^NSEBANK", "BANKNIFTY", "Bank Nifty", "பேங்க் நிஃப்டி", "NSE", "ബാങ്ക് നിഫ്റ്റി"),
    ("^BSESN", "SENSEX", "Sensex", "சென்செக்ஸ்", "BSE", "സെൻസെക്സ്"),
]
CUES = [
    ("^INDIAVIX", "India VIX", "இந்திய விக்ஸ்", "ഇന്ത്യ വിക്സ്"),
    ("BZ=F", "Brent (USD/bbl)", "பிரெண்ட் (டாலர்/பீப்பாய்)", "ബ്രെന്റ് (ഡോളർ/ബാരൽ)"),
    ("^GSPC", "S&P 500", "எஸ் அண்ட் பி 500", "എസ് ആൻഡ് പി 500"),
    ("^TNX", "US 10Y yield (%)", "அமெரிக்க 10 ஆண்டு அரசுப் பத்திர மகசூல் (%)", "യുഎസ് പത്തുവർഷ കടപ്പത്ര ആദായം (%)"),
    ("GC=F", "Gold futures (USD/oz)", "தங்க ஃபியூச்சர்ஸ் (டாலர்/அவுன்ஸ்)", "സ്വർണ ഫ്യൂച്ചേഴ്സ് (ഡോളർ/ഔൺസ്)"),
    ("^HSI", "Hang Seng", "ஹாங் செங்", "ഹാങ് സെങ്"),
    ("^FTSE", "FTSE 100", "எஃப்.டி.எஸ்.இ. 100", "എഫ്.ടി.എസ്.ഇ. 100"),
]


filing_names = {"trading-window notice": "വ്യാപാര കാലയളവ് സംബന്ധിച്ച അറിയിപ്പ്",
                "SAST disclosure": "ഏറ്റെടുക്കൽ അറിയിപ്പ്", "PIT disclosure": "ഇൻസൈഡർ ഇടപാട് അറിയിപ്പ്",
                "results filing": "സാമ്പത്തിക ഫലം", "deal/order filing": "കരാർ അറിയിപ്പ്"}


def snapshot(today):
    cutoff = min(datetime.now(IST), datetime.combine(today, time(8, 30), IST))
    en = ["## English", f"Indian market briefing · {cutoff:%d %b %Y, %H:%M} IST"]
    ta = ["## தமிழ்", f"இந்தியச் சந்தை அறிக்கை · {cutoff:%d-%m-%Y %H:%M} இந்திய நேரம்"]
    ml = ["## മലയാളം", f"ഇന്ത്യൻ വിപണി · {cutoff:%d-%m-%Y %H:%M} IST"]
    headings = [
        ("GIFT Nifty and the opening outlook", "GIFT நிஃப்டி மற்றும் தொடக்க எதிர்பார்ப்பு", "ഗിഫ്റ്റ് നിഫ്റ്റിയും വിപണി തുടക്കവും"),
        ("US equities, bonds and policy", "அமெரிக்கப் பங்குகள், பத்திரங்கள் மற்றும் அரசுக் கொள்கை", "അമേരിക്കൻ ഓഹരികളും കടപ്പത്രങ്ങളും നയവും"),
        ("World politics", "உலக அரசியல்", "ലോക രാഷ്ട്രീയം"),
        ("Trade and company disclosures", "வர்த்தகம் மற்றும் நிறுவன அறிவிப்புகள்", "വ്യാപാരവും കമ്പനി അറിയിപ്പുകളും"),
        ("Global markets and gold", "உலகச் சந்தைகள் மற்றும் தங்கம்", "ആഗോള വിപണിയും സ്വർണവും"),
        ("Indian indices and institutional flows", "இந்தியக் குறியீடுகளும் நிறுவன முதலீடுகளும்", "ഇന്ത്യൻ സൂചികകളും സ്ഥാപന നിക്ഷേപങ്ങളും"),
    ]
    sections = [[] for _ in headings]
    section = 0
    def add(english, tamil, mal):
        sections[section].append((english, tamil, mal))

    sources = {CALENDAR, "https://finance.yahoo.com/markets/world-indices/"}
    with ThreadPoolExecutor(max_workers=8) as pool:
        def job(fn, *args):
            return pool.submit(optional, fn, *args)
        start = datetime.now(IST)
        morning = start.date() == today and start.time() < time(9, 15)
        gift_job = job(live_gift) if morning else None
        calendar_job = job(holidays)
        charts = {s: job(chart, s, cutoff, True) for s, *_ in INDICES}
        calendar = calendar_job.result()
        if calendar is None:
            add("Exchange calendar unavailable; weekday schedule assumed.",
                "சந்தை நாள்காட்டி கிடைக்கவில்லை; வார நாட்கள் அடிப்படையில் கணிக்கப்பட்டது.",
                "വിപണി കലണ്ടർ ലഭ്യമല്ല. സാധാരണ പ്രവൃത്തിദിനങ്ങൾ കണക്കാക്കിയിരിക്കുന്നു.")
        closed = not any(trading_day(today, calendar, ex) for ex in ("NSE", "BSE"))
        if closed:
            next_day = today + timedelta(days=1)
            while not any(trading_day(next_day, calendar, ex) for ex in ("NSE", "BSE")):
                next_day += timedelta(days=1)
            add(f"Market closed. Next expected session: {next_day}. Watch the prior-session pivot.",
                f"சந்தை விடுமுறை. அடுத்த எதிர்பார்க்கப்படும் அமர்வு: {next_day}. முந்தைய அமர்வின் மைய அளவைக் கவனிக்கவும்.",
                f"ഇന്ന് വിപണി അവധിയാണ്. അടുത്ത വ്യാപാരദിനം {next_day} ആകുമെന്ന് പ്രതീക്ഷിക്കുന്നു. മുൻ വ്യാപാരദിനത്തിലെ പിവറ്റ് ശ്രദ്ധിക്കുക.")
        else:
            flow_job = job(flows, cutoff)
            filing_job, deal_job = job(filings, cutoff), job(large_deals, cutoff)
            cues = {s: job(chart, s, cutoff, s == "^INDIAVIX") for s, *_ in CUES}
            news = [job(headline, query, "en", cutoff) for _, _, query, _ in TOPICS]
            feeds = [job(publisher_news, url, cutoff) for url in (
                "https://feeds.bbci.co.uk/news/world/middle_east/rss.xml",
                "https://feeds.bbci.co.uk/news/world/europe/rss.xml",
                "https://feeds.bbci.co.uk/news/business/rss.xml",
                "https://economictimes.indiatimes.com/markets/stocks/rssfeeds/2146842.cms",
            )]
        gift_quote = gift_job.result() if gift_job and not closed else None
        if not closed and not gift_quote:
            gift_quote = optional(gift, start if morning else cutoff)
        if gift_quote and gift_quote[0].time() >= time(9, 15):
            gift_quote = None
        if gift_quote:
            stamp, price, pct, details = gift_quote
            add(f"GIFT Nifty {price:,.2f} ({pct:+.2f}%) · {stamp:%d/%m %H:%M} IST",
                f"கிஃப்ட் நிஃப்டி {price:,.2f} ({pct:+.2f}%) · {stamp:%d/%m %H:%M}",
                f"ഗിഫ്റ്റ് നിഫ്റ്റി {price:,.2f} ({pct:+.2f}%) · {stamp:%d/%m %H:%M} IST")
            if details:
                prev, opening, high, low = details
                figures = f"{prev:,.2f} / {opening:,.2f} / {high:,.2f} / {low:,.2f}"
                add(f"Moneycontrol · indicative · {price-prev:+,.2f} pts. Prior close / open / high / low: {figures}",
                    f"மனிகன்ட்ரோல் · மதிப்பீடு · {price-prev:+,.2f} புள்ளிகள். முந்தைய முடிவு / தொடக்கம் / உச்சம் / குறைவு: {figures}",
                    f"മണികൺട്രോൾ · സൂചന · {price-prev:+,.2f} പോയിന്റ്. മുൻ ക്ലോസ് / തുടക്കം / ഉയരം / താഴ്ച: {figures}")
                sources.add(MONEYCONTROL)
            else:
                add("Source · NSE fallback", "மாற்று ஆதாரம் · NSE", "പകരം ഉറവിടം · NSE")
                sources.add(NSE + "marketStatus")
        elif not closed:
            add("GIFT Nifty: no verified recent quote; opening points unavailable.",
                "கிஃப்ட் நிஃப்டியின் சமீபத்திய விலை உறுதியாகவில்லை; தொடக்கப் புள்ளிகள் கிடைக்கவில்லை.",
                "ഗിഫ്റ്റ് നിഫ്റ്റിയുടെ പുതിയ വില സ്ഥിരീകരിക്കാൻ കഴിഞ്ഞില്ല. തുടക്കനില കണക്കാക്കിയിട്ടില്ല.")
        chains = {}
        if not closed:
            add("Zones are pivot-based scenarios. Peak OI and aggregate cash flows cannot establish who will defend a price.",
                "இவை மையப் புள்ளி அடிப்படையிலான சாத்தியமான பகுதிகள். மொத்தப் பணப்புழக்கமும் நிலுவை ஒப்பந்தங்களும் எந்த விலையில் யார் வாங்குவார்கள் என்பதை உறுதிப்படுத்துவதில்லை.",
                "ഈ മേഖലകൾ പിവറ്റിനെ അടിസ്ഥാനമാക്കിയുള്ള അനുമാനങ്ങളാണ്. നിലുവയുള്ള കരാറുകളും പണമൊഴുക്കും മാത്രം നോക്കി ആരാണ് എവിടെ വാങ്ങുകയെന്ന് ഉറപ്പിക്കാനാവില്ല.")
        valid = 0
        section = 5
        for symbol, ticker, name, tamil, exchange, mal in INDICES:
            rows = charts[symbol].result()
            if not rows or len(rows) < 2:
                add(f"{name}: data unavailable.", f"{tamil}: தரவு கிடைக்கவில்லை.",
                    f"{mal}: വിവരങ്ങൾ ലഭ്യമല്ല.")
                continue
            valid += 1
            day, h, l, c = rows[-1]
            change = (c / rows[-2][3] - 1) * 100
            p = (h+l+c)/3
            fig = f"{c:,.2f} ({change:+.2f}%) · {day}"
            add(f"\n{name} close {fig}", f"\n{tamil} நிறைவு {fig}",
                f"\n{mal} ക്ലോസ് {fig}")
            if not trading_day(today, calendar, exchange):
                add(f"Closed · Pivot {p:,.0f}", f"விடுமுறை · மையம் {p:,.0f}",
                    f"അവധി · പിവറ്റ് {p:,.0f}")
                continue
            add(f"Prior high {h:,.2f} · low {l:,.2f}", f"முந்தைய உச்சம் {h:,.2f} · குறைந்தபட்சம் {l:,.2f}",
                f"മുൻ വ്യാപാരദിനം ഉയരം {h:,.2f} · താഴ്ച {l:,.2f}")
            if gift_quote:
                indicative = c * (1 + gift_quote[2]/100)
                add(f"Indicative open {indicative:,.0f} ({indicative-c:+,.0f}); GIFT % proxy.",
                    f"தொடக்க மதிப்பீடு {indicative:,.0f} ({indicative-c:+,.0f}); கிஃப்ட் சதவீத அடிப்படை.",
                    f"ഏകദേശ തുടക്കം {indicative:,.0f} ({indicative-c:+,.0f}) ഗിഫ്റ്റ് നിഫ്റ്റിയുടെ മാറ്റം അടിസ്ഥാനമാക്കി.")
            else:
                indicative = c
            s3, s2, s1 = l-2*(h-p), p-(h-l), 2*p-h
            r1, r2, r3 = 2*p-l, p+(h-l), h+2*(p-l)
            recent = rows[-15:]
            width = mean(max(b[1]-b[2], abs(b[1]-a[3]), abs(b[2]-a[3])) for a,b in zip(recent,recent[1:]))
            band = f"{indicative-width/2:,.0f}–{indicative+width/2:,.0f}"
            cells = "|".join(f"{v:,.0f}" for v in (s3, s2, s1, p, r1, r2, r3))
            table = "\n|---|---|---|---|---|---|---|---|\n|" + cells + "|" + band + "|\n"
            add("\n|S3|S2|S1|PP|R1|R2|R3|Day range|" + table,
                "\n|S3|S2|S1|PP|R1|R2|R3|நாள் வரம்பு|" + table,
                f"\n|S3|S2|S1|PP|R1|R2|R3|ദിനപരിധി|{table}")
            add(f"Seller support {s2:,.0f}–{s1:,.0f} · potential DII strong support {s3:,.0f}–{s2:,.0f}",
                f"புட் விற்பனையாளர் ஆதரவு {s2:,.0f}–{s1:,.0f} · உள்நாட்டு நிறுவனங்கள் வாங்கக்கூடிய பகுதி {s3:,.0f}–{s2:,.0f}",
                f"പുട്ട് വിൽപ്പനക്കാരുടെ പിന്തുണ {s2:,.0f}–{s1:,.0f} · ആഭ്യന്തര സ്ഥാപനങ്ങൾ വാങ്ങാനിടയുള്ള മേഖല {s3:,.0f}–{s2:,.0f}")
            add(f"Resistance {r1:,.0f}–{r2:,.0f} · strong resistance {r3:,.0f}",
                f"எதிர்ப்பு {r1:,.0f}–{r2:,.0f} · வலுவான எதிர்ப்பு {r3:,.0f}",
                f"പ്രതിരോധം {r1:,.0f}–{r2:,.0f} · ശക്തമായ പ്രതിരോധം {r3:,.0f}")
            vix = cues["^INDIAVIX"].result()
            if vix and vix[-1][0] == day:
                move = vix[-1][3] / 365**0.5
                estimate = f"±{move:.2f}% (±{c*move/100:,.0f})"
                add(f"India VIX 1-day {'proxy' if ticker != 'NIFTY' else 'move'} {estimate} · VIX/√365",
                    f"இந்தியா விக்ஸ் அடிப்படையிலான ஒரு நாள் மதிப்பீடு {estimate} · விக்ஸ்/√365",
                    f"ഇന്ത്യ വിക്സ് പ്രകാരമുള്ള ഏകദേശ ദിനചലനം {estimate} · VIX/√365")
            add(f"Estimated range {band} ({len(recent)-1}-session mean true range).",
                f"மதிப்பிடப்பட்ட வரம்பு {band} ({len(recent)-1} அமர்வுகளின் சராசரி விலை நகர்வின் அடிப்படையில்).",
                f"പ്രതീക്ഷിക്കുന്ന പരിധി {band} ({len(recent)-1} ദിവസത്തെ ശരാശരി വിലവ്യാപ്തി).")
            key = (exchange, day)
            if key not in chains:
                chains[key] = job(option_levels, exchange, day, today)
            data = chains[key].result()
            if data and ticker in data[0]:
                expiry, call, put, pain, ratio = data[0][ticker]
                sources.add(data[1])
                values = f"{call:,.0f} / {put:,.0f} / {pain:,.0f} / {ratio:.2f}"
                inside = s2 <= put <= s1
                add(f"Peak put OI {put:,.0f} is {'inside' if inside else 'outside'} S2–S1. Call wall reference {call:,.0f}.",
                    f"அதிக புட் நிலுவை {put:,.0f} என்பது S2–S1 பகுதிக்கு {'உள்ளே' if inside else 'வெளியே'} உள்ளது. அதிக கால் நிலுவை {call:,.0f}.",
                    f"പുട്ട് നിലുവ ഏറ്റവും കൂടുതൽ {put:,.0f}ൽ, S2–S1 മേഖലയ്ക്ക് {'അകത്ത്' if inside else 'പുറത്ത്'}. കോൾ നിലുവ ഏറ്റവും കൂടുതൽ {call:,.0f}ൽ.")
                add(f"Expiry {expiry} · peak call/put OI, max pain, PCR: {values}",
                    f"காலாவதி {expiry} · அதிக கால்/புட் நிலை, மேக்ஸ் பெயின், விகிதம்: {values}",
                    f"കാലാവധി {expiry} · കോൾ / പുട്ട് ഉച്ചനില, മാക്സ് പെയിൻ, PCR: {values}")
            else:
                add("OI / max pain / PCR unavailable.", "நிலுவை ஒப்பந்தங்கள் / மேக்ஸ் பெயின் / விகிதம் கிடைக்கவில்லை.",
                    "നിലുവയുള്ള കരാറുകൾ, മാക്സ് പെയിൻ, PCR എന്നിവ ലഭ്യമല്ല.")
        if not valid:
            raise SystemExit("No verifiable Indian index prices.")
        if not closed:
            for symbol, name, tamil, mal in CUES:
                section = 1 if symbol in ("^GSPC", "^TNX") else 5 if symbol == "^INDIAVIX" else 4
                rows = cues[symbol].result()
                if rows and len(rows) >= 2:
                    day, _, _, value = rows[-1]
                    diff = value - rows[-2][3]
                    figures = f"{value:,.2f} ({diff:+.2f}) · {day}"
                    add(f"{name}: {figures}", f"{tamil}: {figures}",
                        f"{mal}: {figures}")
                    if symbol == "^TNX" and abs(diff) >= 0.01:
                        if diff > 0:
                            add("Higher US yields make dollar bonds more competitive for global capital.",
                                "அமெரிக்கப் பத்திரங்களின் மகசூல் உயர்ந்ததால், இந்தியப் பங்குகளுக்குப் போட்டியாக டாலர் பத்திரங்களின் ஈர்ப்பு அதிகரிக்கலாம்.",
                                "അമേരിക്കൻ കടപ്പത്രങ്ങളുടെ ആദായം ഉയരുന്നത് ഡോളർ നിക്ഷേപങ്ങളുടെ ആകർഷണം കൂട്ടാം.")
                        else:
                            add("Lower US yields ease one source of competition for investment in Indian equities.",
                                "அமெரிக்கப் பத்திர மகசூல் குறைந்ததால், இந்தியப் பங்குகளிலிருந்து டாலர் பத்திரங்களுக்கு முதலீடு மாறும் அழுத்தம் தணியலாம்.",
                                "അമേരിക്കൻ കടപ്പത്രങ്ങളുടെ ആദായം കുറഞ്ഞാൽ ഇന്ത്യൻ ഓഹരികളിൽ നിന്നുള്ള മൂലധന പിൻവലിക്കൽ മന്ദഗതിയിലായേക്കാം.")
                else:
                    add(f"{name}: unavailable.", f"{tamil}: கிடைக்கவில்லை.",
                        f"{mal}: ലഭ്യമല്ല.")
            cash = flow_job.result()
            section = 5
            if cash:
                sources.add(NSE + "fiidiiTradeReact")
                if len(cash) == 2 and cash[0][1] == cash[1][1]:
                    net = sum(value for _, _, value in cash)
                    action = "bought" if net >= 0 else "sold"
                    verb = "வாங்கின" if net >= 0 else "விற்றன"
                    add(f"On {cash[0][1]}, foreign and domestic institutions together {action} a net ₹{abs(net):,.0f} crore.",
                        f"{cash[0][1]} அன்று வெளிநாட்டு மற்றும் உள்நாட்டு முதலீட்டு நிறுவனங்கள் சேர்ந்து நிகரமாக ₹{abs(net):,.0f} கோடிக்கு பங்குகளை {verb}.",
                        f"{cash[0][1]}ൽ ആഭ്യന്തര, വിദേശ സ്ഥാപനങ്ങളുടെ ആകെ നികര {'വാങ്ങൽ' if net >= 0 else 'വിൽപ്പന'} ₹{abs(net):,.0f} കോടി.")
                for label, day, value in cash:
                    tamil = "வெளிநாட்டு நிறுவனங்கள்" if "FII" in label.upper() else "உள்நாட்டு நிறுவனங்கள்"
                    add(f"{label} net ₹{value:+,.0f} crore · {day}", f"{tamil} நிகரம் ₹{value:+,.0f} கோடி · {day}",
                        f"{label} നികരം ₹{value:+,.0f} കോടി · {day}")
            else:
                add("FII/DII net flows unavailable.", "வெளிநாட்டு / உள்நாட்டு நிறுவன நிகரப் பாய்ச்சல் கிடைக்கவில்லை.",
                    "സ്ഥാപനങ്ങളുടെ പണമൊഴുക്ക് ലഭ്യമല്ല.")
            section = 3
            notices = filing_job.result()
            if notices:
                seen = set()
                for stamp, ticker, category, tamil, url in notices:
                    if category in seen:
                        continue
                    seen.add(category)
                    add(f"[{ticker}]({url}) · {category} · {stamp:%d/%m %H:%M}",
                        f"[{ticker}]({url}) · {tamil} · {stamp:%d/%m %H:%M}",
                        f"[{ticker}]({url}) · {filing_names[category]} · {stamp:%d/%m %H:%M}")
                    if len(seen) == 3:
                        break
            else:
                add("No verified filing in the 24-hour feed.", "24 மணி நேரத் தரவில் உறுதியான அறிவிப்பு கிடைக்கவில்லை.",
                    "കഴിഞ്ഞ 24 മണിക്കൂറിൽ പുതിയ രേഖ സ്ഥിരീകരിക്കാനായില്ല.")
            deals = deal_job.result()
            if deals:
                sources.add(NSE + "snapshot-capital-market-largedeal")
                for kind, day, value, ticker, side in deals:
                    label = "Bulk" if kind.startswith("BULK") else "Block"
                    tamil = "மொத்த" if kind.startswith("BULK") else "தொகுப்பு"
                    direction = "வாங்கல்" if side.upper() == "BUY" else "விற்பனை"
                    add(f"{label} deal · {ticker} {side} ₹{value:,.1f} crore · {day}",
                        f"{tamil} பரிவர்த்தனை · {ticker} {direction} ₹{value:,.1f} கோடி · {day}",
                        f"{'ബൾക്ക്' if label == 'Bulk' else 'ബ്ലോക്ക്'} ഇടപാട് · {ticker} {'വാങ്ങൽ' if side.upper() == 'BUY' else 'വിൽപ്പന'} ₹{value:,.1f} കോടി · {day}")
            else:
                add("Bulk/block data unavailable.", "மொத்த / தொகுப்புப் பரிவர்த்தனை தரவு கிடைக்கவில்லை.",
                    "ബൾക്ക്, ബ്ലോക്ക് വിവരങ്ങൾ ലഭ്യമല്ല.")
            items = [(topic[0], future.result()) for topic, future in zip(TOPICS, news)]
            stories = sorted([story for feed in feeds for story in (feed.result() or [])], reverse=True)
            patterns = {"Iran & US": r"iran|hormuz", "Russia & Ukraine": r"ukrain",
                        "Companies": r"quarterly|net profit|earnings|order win",
                        "US policy & bonds": r"federal reserve|us treasury|white house",
                        "Global trade": r"tariffs|trade deal|trade agreement",
                        "Global economy": r"crude oil|oil prices|inflation"}
            used = set()
            for index, (desk, _) in enumerate(items):
                if desk in patterns:
                    for story in stories:
                        if story[3] not in used and re.search(patterns[desk], story[1], re.I):
                            items[index] = (desk, story)
                            used.add(story[3])
                            break
            notes = news_notes(items)
            if not notes:
                section = 2
                add("Insufficient detail for a news assessment in the last 24 hours.",
                    "கடந்த 24 மணி நேரச் செய்திகளில் சந்தைத் தாக்கத்தை மதிப்பிடப் போதிய விவரங்கள் கிடைக்கவில்லை.",
                    "കഴിഞ്ഞ 24 മണിക്കൂറിലെ വാർത്തകളിൽ വിപണി സ്വാധീനം വിലയിരുത്താൻ മതിയായ വിവരമില്ല.")
            desks = {"US policy & bonds": 1, "Iran & US": 2, "Russia & Ukraine": 2,
                     "Global economy": 4, "Deals & disclosures": 3, "Global trade": 3,
                     "Companies": 3, "Opening cues": 0}
            for i, (english, tamil, mal) in notes.items():
                label, item = items[i]
                section = desks[label]
                stamp, _, publisher, url = item
                credit = f"[{publisher}]({url}) · {stamp:%d/%m %H:%M}"
                add(f"{english} ({credit})", f"{tamil} ({credit})",
                    f"{mal} ({credit})")
            if not sections[2]:
                section = 2
                add("No sufficiently specific geopolitical update in the reporting window.",
                    "கடந்த 24 மணி நேரத்தில் தெளிவான விவரங்களுடன் உறுதிப்படுத்தக்கூடிய உலக அரசியல் செய்தி கிடைக்கவில்லை.",
                    "ലോക രാഷ്ട്രീയത്തിലെ മാറ്റങ്ങൾ വിലയിരുത്താൻ മതിയായ വിവരങ്ങൾ ലഭ്യമല്ല.")
    for i, entries in enumerate(sections):
        if not entries:
            continue
        if not closed:
            en.append(f"\n{i+1}. {headings[i][0]}")
            ta.append(f"\n{i+1}. {headings[i][1]}")
            ml.append(f"\n{i+1}. {headings[i][2]}")
        for english, tamil, mal in entries:
            en.append(english)
            ta.append(tamil)
            ml.append(mal)
    for url in sorted(sources):
        en.append("Source: " + url)
        ta.append("ஆதாரம்: " + url)
    return "\n".join(en + [""] + ta + [""] + ml)
