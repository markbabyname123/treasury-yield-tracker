#!/usr/bin/env python3
"""Refresh Treasury yields (U.S. Treasury daily par yield curve CSV, keyless) and related rates (FRED graph CSV, keyless)
baked into index.html. I-bond and top-CD figures are maintained by hand in index.html (IBOND / CDS) because they
change only twice a year / have no official feed. On failure the page keeps its current data."""
import csv, datetime, io
from datautil import fetch, read, write, region, js_var, set_data_date, status, warn

COLS = [("1M", "1 Mo"), ("2M", "2 Mo"), ("3M", "3 Mo"), ("4M", "4 Mo"), ("6M", "6 Mo"), ("1Y", "1 Yr"), ("2Y", "2 Yr"), ("3Y", "3 Yr"),
        ("5Y", "5 Yr"), ("7Y", "7 Yr"), ("10Y", "10 Yr"), ("20Y", "20 Yr"), ("30Y", "30 Yr")]

def treasury_year(y):
    url = (f"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{y}/all"
           f"?type=daily_treasury_yield_curve&field_tdr_date_value={y}&page&_format=csv")
    rows = []
    for r in csv.DictReader(io.StringIO(fetch(url))):
        d = datetime.datetime.strptime(r["Date"], "%m/%d/%Y").date()
        vals = {}
        for lab, col in COLS:
            v = (r.get(col) or "").strip()
            vals[lab] = float(v) if v not in ("", "N/A") else None
        rows.append((d, vals))
    return rows

def on_or_before(rows, d):
    best = None
    for rd, v in rows:
        if rd <= d and (best is None or rd > best[0]): best = (rd, v)
    return best

def fred_last(sid):
    txt = fetch(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}")
    last = None
    for r in csv.reader(io.StringIO(txt)):
        if len(r) == 2 and r[1] not in ("", ".") and r[0][:1].isdigit(): last = (r[0], float(r[1]))
    return last

def bp(a, b):
    return None if a is None or b is None else int(round((a - b) * 100))

def main():
    today = datetime.date.today()
    try:
        rows = treasury_year(today.year) + treasury_year(today.year - 1)
        rows.sort(key=lambda r: r[0])
    except Exception as e:
        warn(f"Treasury feed unavailable, keeping current data: {e}"); status(result="skipped", reason=str(e)[:200]); return
    L = rows[-1]; P = rows[-2]
    M = on_or_before(rows, L[0] - datetime.timedelta(days=30))
    def year_ago(d):
        try: return d.replace(year=d.year - 1)
        except ValueError: return d - datetime.timedelta(days=365)
    Y = on_or_before(rows, year_ago(L[0]))
    curve = []
    for lab, _ in COLS:
        y = L[1][lab]
        if y is None: continue
        curve.append({"label": lab, "y": y, "d1": bp(y, P[1][lab]), "dm": bp(y, M[1][lab]) if M else None, "dy": bp(y, Y[1][lab]) if Y else None})
    if len(curve) < 10:
        warn("Treasury row incomplete; keeping current data"); status(result="skipped", reason="incomplete row"); return
    recent = [[d.isoformat()] + [v[k] for k in ("3M", "2Y", "5Y", "10Y", "30Y")] for d, v in rows[-5:][::-1]]
    rates, fdic = {}, {}
    try:
        lo, hi = fred_last("DFEDTARL"), fred_last("DFEDTARU")
        rates.update(ff_lo=lo[1], ff_hi=hi[1])
        e = fred_last("EFFR"); rates.update(effr=e[1], effr_date=e[0])
        s = fred_last("SOFR"); rates.update(sofr=s[1], sofr_date=s[0])
        t = fred_last("DFII10"); rates.update(tips10=t[1], tips_date=t[0])
        b = fred_last("T10YIE"); rates.update(be10=b[1])
        for key, sid in (("m6", "NDR6MCD"), ("m12", "NDR12MCD"), ("m60", "NDR60MCD")):
            v = fred_last(sid); fdic[key] = round(v[1], 2); fdic["month"] = v[0]
    except Exception as ex:
        warn(f"FRED unavailable ({ex}); keeping previous related rates")
        old = read(); import json
        try:
            prev = json.loads(region(old, "TD").split("=", 1)[1].strip().rstrip(";"))
            rates = rates or prev.get("rates", {}); fdic = fdic or prev.get("fdic", {})
        except Exception: pass
    now = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    td = {"asof": L[0].isoformat(), "updated": now, "curve": curve, "recent": recent, "rates": rates, "fdic": fdic}
    write(region(read(), "TD", js_var("TD", td)))
    set_data_date(now)
    status(result="updated", asof=td["asof"], maturities=len(curve))

if __name__ == "__main__":
    main()
