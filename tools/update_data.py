#!/usr/bin/env python3
"""Refresh the rates baked into index.html. All sources are U.S. government / Federal Reserve Bank of New York, keyless:
- U.S. Treasury daily par yield curve CSV (nominal) and daily par real yield curve CSV (TIPS). 10-year breakeven = nominal 10Y - real 10Y.
- Federal Reserve Bank of New York markets API: fed funds target range, EFFR, SOFR.
- FDIC National Rates and Rate Caps page: FDIC national average CD rates.
- Treasury Fiscal Data "I Bonds Interest Rates" API: Series I savings bond rates (composite, fixed, inflation; prior period; older fixed rates).
On failure of any source the page keeps its previous values for that source and the job still succeeds."""
import csv, datetime, html as htmlmod, io, json, re
from datautil import fetch, fetch_json, read, write, region, js_var, set_data_date, status, warn

COLS = [("1M", "1 Mo"), ("2M", "2 Mo"), ("3M", "3 Mo"), ("4M", "4 Mo"), ("6M", "6 Mo"), ("1Y", "1 Yr"), ("2Y", "2 Yr"), ("3Y", "3 Yr"),
        ("5Y", "5 Yr"), ("7Y", "7 Yr"), ("10Y", "10 Yr"), ("20Y", "20 Yr"), ("30Y", "30 Yr")]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]

def treasury_year(y, kind="daily_treasury_yield_curve"):
    url = (f"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{y}/all"
           f"?type={kind}&field_tdr_date_value={y}&page&_format=csv")
    rows = []
    for r in csv.DictReader(io.StringIO(fetch(url))):
        r = {(k or "").strip().lower(): v for k, v in r.items()}   # real-yield file uses "10 YR", nominal uses "10 Yr"
        d = datetime.datetime.strptime(r["date"], "%m/%d/%Y").date()
        vals = {}
        for lab, col in COLS:
            v = (r.get(col.lower()) or "").strip()
            if v in ("", "N/A"):
                continue
            try: vals[lab] = float(v)
            except ValueError: pass
        rows.append((d, vals))
    return rows

def on_or_before(rows, d):
    best = None
    for rd, v in rows:
        if rd <= d and (best is None or rd > best[0]): best = (rd, v)
    return best

def bp(a, b):
    return None if a is None or b is None else int(round((a - b) * 100))

def prev_td(html):
    try:
        return json.loads(region(html, "TD").split("=", 1)[1].strip().rstrip(";"))
    except Exception:
        return {}

def nyfed_rates(rates):
    d = fetch_json("https://markets.newyorkfed.org/api/rates/all/latest.json")
    by = {r.get("type"): r for r in d.get("refRates", [])}
    e = by.get("EFFR")
    if e and e.get("percentRate") is not None:
        rates.update(effr=float(e["percentRate"]), effr_date=e["effectiveDate"])
        if e.get("targetRateFrom") is not None and e.get("targetRateTo") is not None:
            rates.update(ff_lo=float(e["targetRateFrom"]), ff_hi=float(e["targetRateTo"]))
    s = by.get("SOFR")
    if s and s.get("percentRate") is not None:
        rates.update(sofr=float(s["percentRate"]), sofr_date=s["effectiveDate"])
    if "effr" not in rates or "sofr" not in rates or "ff_lo" not in rates:
        raise RuntimeError("NY Fed response missing EFFR/SOFR/target range")

def real_yield_10y(year, nominal_date):
    rows = treasury_year(year, "daily_treasury_real_yield_curve") + treasury_year(year - 1, "daily_treasury_real_yield_curve")
    rows = [(d, v) for d, v in rows if "10Y" in v]
    rows.sort(key=lambda r: r[0])
    hit = on_or_before(rows, nominal_date)
    if not hit or (nominal_date - hit[0]).days > 7:
        raise RuntimeError("no recent real yield row")
    return hit[0].isoformat(), hit[1]["10Y"]

def fdic_rates():
    h = fetch("https://www.fdic.gov/national-rates-and-rate-caps")
    m = re.search(r"National Rates and Rate Caps\s*(?:–|-|&ndash;|&#8211;)\s*([A-Z][a-z]+)\s+(\d{4})", h)
    out = {}
    if m and m.group(1) in MONTHS:
        out["month"] = f"{m.group(2)}-{MONTHS.index(m.group(1)) + 1:02d}-01"
    for label, key in (("6 month CD", "m6"), ("12 month CD", "m12"), ("60 month CD", "m60")):
        r = re.search(r"<td>\s*" + re.escape(label) + r"\s*</td>\s*<td>\s*([0-9.]+)\s*</td>", h)
        if r: out[key] = round(float(r.group(1)), 2)
    if not all(k in out for k in ("month", "m6", "m12", "m60")):
        raise RuntimeError("FDIC page layout changed")
    return out

def fmt_period(start, end):
    s = datetime.date.fromisoformat(start); e = datetime.date.fromisoformat(end)
    return f"{MONTHS[s.month - 1][:3]} {s.day}, {s.year} – {MONTHS[e.month - 1][:3]} {e.day}, {e.year}"

def month_year(ym):
    y, m = ym.split("-")
    return f"{MONTHS[int(m) - 1]} {y}"

def ibond():
    base = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/i_bonds_interest_rates"
    rows = []
    for p in (1, 2, 3):
        d = fetch_json(f"{base}?page%5Bsize%5D=10000&page%5Bnumber%5D={p}")
        rows += d.get("data", [])
        if len(d.get("data", [])) < 10000: break
    new = sorted([r for r in rows if r["issue_year_month"] == r["earning_period"]], key=lambda r: r["earning_period"])
    if len(new) < 4: raise RuntimeError("Fiscal Data I bond rows missing")
    cur, prev = new[-1], new[-2]
    ep = cur["earning_period"]
    period_rows = [r for r in rows if r["earning_period"] == ep]
    def older(fr):
        m = sorted({r["combined_rate"] for r in period_rows if r["fixed_rate"] == fr})
        return float(m[0]) if m else None
    fixed = float(cur["fixed_rate"]); semi = float(cur["semi_annual_inflation_rate"]); comp = float(cur["combined_rate"])
    higher = [r["earning_period"] for r in new[:-1] if float(r["fixed_rate"]) >= fixed]
    since = f" is the highest since {month_year(higher[-1])}" if higher else " is the highest on record"
    o90, o00 = older("0.90"), older("0.00")
    older_txt = ""
    if o90 is not None and o00 is not None:
        older_txt = f"Older bonds keep their own fixed rate: a 0.90% fixed bond now earns {o90:.2f}%; a 0% fixed bond earns {o00:.2f}%."
    return {
        "period": fmt_period(cur["earning_period_start"], cur["earning_period_end"]),
        "start": cur["earning_period_start"], "end": cur["earning_period_end"],
        "composite": comp, "fixed": fixed, "semi": semi, "prior": float(prev["combined_rate"]),
        "fixedNote": f"The fixed rate of {fixed:.2f}%{since} and stays with the bond for its 30-year life.",
        "cpiNote": f"The {semi:.2f}% semiannual inflation rate is set from the change in CPI-U over the prior six months.",
        "older": older_txt,
    }

def main():
    today = datetime.date.today()
    html = read()
    old = prev_td(html)
    try:
        rows = treasury_year(today.year) + treasury_year(today.year - 1)
        rows = [(d, v) for d, v in rows if v]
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
        y = L[1].get(lab)
        if y is None: continue
        curve.append({"label": lab, "y": y, "d1": bp(y, P[1].get(lab)), "dm": bp(y, M[1].get(lab)) if M else None, "dy": bp(y, Y[1].get(lab)) if Y else None})
    if len(curve) < 10:
        warn("Treasury row incomplete; keeping current data"); status(result="skipped", reason="incomplete row"); return
    recent = [[d.isoformat()] + [v.get(k) for k in ("3M", "2Y", "5Y", "10Y", "30Y")] for d, v in rows[-5:][::-1]]
    rates = dict(old.get("rates", {}))
    try:
        nyfed_rates(rates)
    except Exception as ex:
        warn(f"NY Fed rates unavailable ({ex}); keeping previous")
    try:
        rd, real10 = real_yield_10y(today.year, L[0])
        rates.update(tips10=real10, tips_date=rd)
        nom10 = L[1].get("10Y")
        if nom10 is not None and rd == L[0].isoformat():
            rates["be10"] = round(nom10 - real10, 2)
    except Exception as ex:
        warn(f"Treasury real yield curve unavailable ({ex}); keeping previous")
    fdic = dict(old.get("fdic", {}))
    try:
        fdic = fdic_rates()
    except Exception as ex:
        warn(f"FDIC national rates unavailable ({ex}); keeping previous")
    ib = old.get("ibond")
    try:
        ib = ibond()
    except Exception as ex:
        warn(f"Fiscal Data I bond rates unavailable ({ex}); keeping previous")
    now = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    td = {"asof": L[0].isoformat(), "updated": now, "curve": curve, "recent": recent, "rates": rates, "fdic": fdic}
    if ib: td["ibond"] = ib
    write(region(html, "TD", js_var("TD", td)))
    set_data_date(now)
    status(result="updated", asof=td["asof"], maturities=len(curve))

if __name__ == "__main__":
    main()
