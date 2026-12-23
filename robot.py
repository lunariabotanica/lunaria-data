"""Lunaria weather robot. Fetches night forecasts for UK towns (Met Office) and US cities (NWS),
writes uk.json, us.json and one frost log per season. Standard library only."""
import json, os, re, sys, time, datetime as dt, urllib.request, urllib.error
UK = """England: South|London 51.507 -0.128|Brighton 50.822 -0.137|Hastings 50.854 0.573|Canterbury 51.280 1.080|Maidstone 51.272 0.522|Guildford 51.236 -0.570|Portsmouth 50.798 -1.091|Southampton 50.904 -1.404|Salisbury 51.069 -1.796|Bournemouth 50.720 -1.880|Reading 51.454 -0.978|Oxford 51.752 -1.258|Aylesbury 51.816 -0.813|Milton Keynes 52.041 -0.756|St Albans 51.753 -0.339|Swindon 51.556 -1.780
England: South West|Bristol 51.454 -2.588|Gloucester 51.864 -2.244|Taunton 51.015 -3.107|Exeter 50.722 -3.534|Barnstaple 51.080 -4.058|Torquay 50.462 -3.525|Plymouth 50.376 -4.143|Truro 50.263 -5.051
England: East|Cambridge 52.205 0.119|Norwich 52.631 1.297|Ipswich 52.057 1.148|Bury St Edmunds 52.246 0.711|Colchester 51.889 0.901|Southend 51.538 0.714|Peterborough 52.574 -0.242|King's Lynn 52.752 0.402|Lincoln 53.231 -0.541
England: Midlands|Birmingham 52.486 -1.890|Coventry 52.407 -1.512|Leicester 52.637 -1.140|Nottingham 52.955 -1.158|Derby 52.922 -1.476|Northampton 52.240 -0.903|Stoke-on-Trent 53.003 -2.179|Shrewsbury 52.707 -2.754|Hereford 52.056 -2.716
England: North|Manchester 53.481 -2.243|Liverpool 53.408 -2.992|Leeds 53.801 -1.549|Sheffield 53.381 -1.470|York 53.960 -1.087|Scarborough 54.283 -0.400|Hull 53.744 -0.334|Lancaster 54.047 -2.801|Kendal 54.328 -2.746|Carlisle 54.892 -2.933|Newcastle 54.978 -1.617|Middlesbrough 54.574 -1.235
Scotland|Edinburgh 55.953 -3.188|Glasgow 55.864 -4.252|Stirling 56.117 -3.937|Perth 56.395 -3.437|Dundee 56.462 -2.971|Aberdeen 57.150 -2.094|Aviemore 57.195 -3.829|Inverness 57.478 -4.225|Fort William 56.820 -5.105|Oban 56.415 -5.471|Ayr 55.459 -4.629|Dumfries 55.071 -3.605|Galashiels 55.617 -2.807|Wick 58.439 -3.094|Stornoway 58.209 -6.388|Kirkwall 58.981 -2.960|Lerwick 60.155 -1.145
Wales|Cardiff 51.482 -3.179|Swansea 51.621 -3.944|Aberystwyth 52.415 -4.083|Llandrindod Wells 52.242 -3.379|Bangor 53.228 -4.129|Wrexham 53.043 -2.993
Northern Ireland|Belfast 54.597 -5.930|Derry 54.997 -7.309|Enniskillen 54.344 -7.632"""
US = "New York 40.7128 -74.0060|Los Angeles 34.0522 -118.2437|Chicago 41.8781 -87.6298|Houston 29.7604 -95.3698|Phoenix 33.4484 -112.0740|Philadelphia 39.9526 -75.1652|San Antonio 29.4241 -98.4936|San Diego 32.7157 -117.1611|Dallas 32.7767 -96.7970|Denver 39.7392 -104.9903|Seattle 47.6062 -122.3321|Atlanta 33.7490 -84.3880|Miami 25.7617 -80.1918|Boston 42.3601 -71.0589|Minneapolis 44.9778 -93.2650"
MO = os.environ.get("MO_URL", "https://data.hub.api.metoffice.gov.uk/sitespecific/v0/point/daily")
NWS = os.environ.get("NWS_URL", "https://api.weather.gov")
KEY = os.environ.get("METOFFICE_API_KEY", "").strip()
UA = "lunariabotanica.com weather box"
DAILY_LIMIT = 345          # free plan is 360 a day; keep a margin
now = dt.datetime.now(dt.timezone.utc); today = now.date().isoformat()
slug = lambda n: re.sub(r"[^a-z]+", "-", n.lower().replace("'", "")).strip("-")
def places(txt): return [(m[1], float(m[2]), float(m[3])) for x in txt.split("|") if (m := re.match(r"(.+) (-?[\d.]+) (-?[\d.]+)$", x))]
def load(f, d):
    try:
        with open(f) as h: return json.load(h)
    except (OSError, ValueError): return d
def save(f, o):
    with open(f, "w") as h: json.dump(o, h, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
def get(url, head, tries=3):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=head), timeout=30) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 429) or k == tries - 1: raise
        except Exception:
            if k == tries - 1: raise
        time.sleep(3 * (k + 1))
def num(v, d=1): return None if v is None else round(float(v), d)

def uk():
    old = load("uk.json", {}); st = load("state.json", {}); used = st.get("calls", 0) if st.get("day") == today else 0
    towns = dict(old.get("towns", {})); ok = 0; err = ""
    todo = [p for line in UK.splitlines() for p in places(line.split("|", 1)[1])]
    if not KEY: return "UK: no METOFFICE_API_KEY secret found", False
    if used + len(todo) > DAILY_LIMIT: return f"UK: skipped, {used} calls already used today", True
    for n, la, lo in todo:
        used += 1
        try:
            js = get(f"{MO}?latitude={la}&longitude={lo}&includeLocationName=true", {"apikey": KEY, "accept": "application/json"}, 1)
            nights = []
            for t in js["features"][0]["properties"]["timeSeries"]:
                if t.get("nightMinScreenTemperature") is None: continue
                g = t.get("midnight10MWindGust")
                nights.append({"d": t["time"][:10], "lo": num(t["nightMinScreenTemperature"]), "a": num(t.get("nightLowerBoundMinTemp")), "b": num(t.get("nightUpperBoundMinTemp")),
                               "c": t.get("nightSignificantWeatherCode"), "s": t.get("nightProbabilityOfSnow"), "r": t.get("nightProbabilityOfPrecipitation"),
                               "g": None if g is None else round(g * 2.23694)})
            if nights: towns[slug(n)] = {"n": n, "t": now.strftime("%Y-%m-%dT%H:%MZ"), "nights": nights}; ok += 1
        except urllib.error.HTTPError as e:
            err = f"HTTP {e.code}"
            if e.code in (401, 403, 429): break
        except Exception as e: err = type(e).__name__
        time.sleep(float(os.environ.get("PAUSE", "0.25")))
    save("state.json", {"day": today, "calls": used})
    if ok: save("uk.json", {"updated": now.strftime("%Y-%m-%dT%H:%MZ"), "source": "Powered by Met Office data", "towns": towns})
    return f"UK: {ok} of {len(todo)} towns, {used} calls today {err}", ok > 0

def us_place(la, lo):
    h = {"User-Agent": UA, "Accept": "application/geo+json"}
    per = get(get(f"{NWS}/points/{la:.4f},{lo:.4f}", h)["properties"]["forecast"], h)["properties"]["periods"]; nights = []
    for p in per:
        if p["isDaytime"]: continue
        s = dt.datetime.fromisoformat(p["startTime"]); d = (s - dt.timedelta(hours=6)).date().isoformat()
        g = re.search(r"gusts as high as (\d+)", p.get("detailedForecast", ""))
        nights.append({"d": d, "lo": p["temperature"], "x": p["shortForecast"], "r": (p.get("probabilityOfPrecipitation") or {}).get("value"), "g": int(g[1]) if g else None})
    al = [{"e": f["properties"]["event"], "x": f["properties"].get("ends") or f["properties"].get("expires")} for f in get(f"{NWS}/alerts/active?point={la:.4f},{lo:.4f}", h)["features"]
          if re.search(r"frost|freeze|cold|wind|winter|snow|blizzard|ice", f["properties"]["event"], re.I)]
    return nights, al
def us():
    old = load("us.json", {}); cities = dict(old.get("cities", {})); ok = 0; err = ""
    for n, la, lo in places(US):
        try:
            nights, al = us_place(la, lo)
            cities[slug(n)] = {"n": n, "t": now.strftime("%Y-%m-%dT%H:%MZ"), "nights": nights, "alerts": al}; ok += 1
        except Exception as e: err = f"{type(e).__name__} {getattr(e, 'code', '')}"
        time.sleep(float(os.environ.get("PAUSE", "0.25")))
    if ok: save("us.json", {"updated": now.strftime("%Y-%m-%dT%H:%MZ"), "source": "US National Weather Service", "cities": cities})
    return f"US: {ok} of 15 cities {err}", ok > 0

def log(f, key, tag):
    """Season log: the last forecast low seen for each night. A season runs from 1 July to 30 June."""
    data = load(f, {}).get(key, {}); y = now.year if now.month >= 7 else now.year - 1; name = f"frost-log-{tag}-{y}-{(y + 1) % 100:02d}.json"
    L = load(name, {"note": "Forecast night lows, not measurements", "since": today, "lows": {}}); keep = {(now.date() - dt.timedelta(days=1)).isoformat(), today}
    for s, p in data.items():
        if p["t"][:10] != today: continue
        for n in p["nights"]:
            if n["d"] == today or (n["d"] in keep and now.hour < 6): L["lows"].setdefault(s, {})[n["d"]] = n["lo"]
    if L["lows"]: save(name, L)
if __name__ == "__main__":
    a, oka = uk(); b, okb = us(); log("uk.json", "towns", "uk"); log("us.json", "cities", "us")
    print(a); print(b)
    sys.exit(0 if oka else 1)
