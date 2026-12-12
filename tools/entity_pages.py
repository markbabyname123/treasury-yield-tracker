#!/usr/bin/env python3
"""Programmatic, pre-rendered pages for Treasury Yield Tracker (Dec 12, 2026), run by tools/sitekit.py build.
Reads the TD block in index.html (U.S. Treasury par yield curve, NY Fed rates, FDIC national CD averages, Treasury Fiscal Data I-bond
rate; refreshed every weekday evening by tools/update_data.py). Each run adds that day's curve to data/yield-history.json so the
history tables grow over time. Writes: rates/ hub, rates/<n>-month|year-treasury-rate/ (13 maturities), yield-curve/,
10-year-vs-2-year-spread/, 10-year-vs-3-month-spread/, treasury-vs-cd-rates/, i-bond-rate/, tips-breakeven-inflation-rate/,
fed-funds-rate-vs-treasury-yields/, and pre-renders the home page numbers into static HTML."""
import os, datetime
from entity_common import E, slug, trunc, page, crumbs, crumbhtml, faqld, faqhtml, table, Out, region_json, load_json, save_json, fill, set_links, fdate

SITE = "Treasury Yield Tracker"
NAMES = {"1M": "1-month", "2M": "2-month", "3M": "3-month", "4M": "4-month", "6M": "6-month", "1Y": "1-year", "2Y": "2-year", "3Y": "3-year", "5Y": "5-year", "7Y": "7-year", "10Y": "10-year", "20Y": "20-year", "30Y": "30-year"}
KIND = lambda l: "Treasury bill" if l.endswith("M") else ("Treasury note" if l in ("2Y", "3Y", "5Y", "7Y", "10Y") or l == "1Y" and False else ("Treasury bond" if l in ("20Y", "30Y") else "Treasury note"))
def kind(l):
    if l.endswith("M") or l == "1Y": return "Treasury bill"
    return "Treasury bond" if l in ("20Y", "30Y") else "Treasury note"
RECENT = ["3M", "2Y", "5Y", "10Y", "30Y"]
def cap(nm): return nm.replace("-month", "-Month").replace("-year", "-Year")
def p2(v): return "\u2014" if v is None else "%.2f%%" % v
def bp(v):
    if v is None: return "\u2014"
    return '<span class="%s">%s bp</span>' % ("down" if v < 0 else "up", ("+%d" % v) if v > 0 else ("\u2212%d" % abs(v) if v < 0 else "0"))
def bpt(v): return "\u2014" if v is None else (("+%d" % v) if v > 0 else ("\u2212%d" % abs(v) if v < 0 else "0")) + " bp"
def rslug(l): return "rates/%s-treasury-rate/" % NAMES[l]

def generate(root, cfg):
    p = os.path.join(root, "index.html"); h = open(p, encoding="utf-8").read()
    TD = region_json(h, "TD"); base = cfg["site_url"].rstrip("/"); asof = TD["asof"]
    curve = TD["curve"]; C = {r["label"]: r for r in curve}; R = TD.get("rates", {}); F = TD.get("fdic", {}); I = TD.get("ibond", {})
    HS = load_json(root, "data/yield-history.json", {"note": "Treasury daily par yield curve closes saved by tools/entity_pages.py on each refresh.", "days": {}})
    for row in TD.get("recent", []):
        d = HS["days"].setdefault(row[0], {})
        for l, v in zip(RECENT, row[1:]):
            if v is not None and l not in d: d[l] = v
    HS["days"][asof] = {r["label"]: r["y"] for r in curve}
    save_json(root, "data/yield-history.json", HS)
    days = sorted(HS["days"].items(), reverse=True)
    D = fdate(asof); Ds = fdate(asof, True)
    o = Out(root, ["rates", "yield-curve", "10-year-vs-2-year-spread", "10-year-vs-3-month-spread", "treasury-vs-cd-rates", "i-bond-rate", "tips-breakeven-inflation-rate", "fed-funds-rate-vs-treasury-yields"])
    src = ('<p class="mut" style="font-size:13px">Sources: U.S. Treasury Daily Treasury Par Yield Curve Rates (close of %s); Federal Reserve Bank of New York (EFFR, SOFR); '
           'FDIC national rates; Treasury Fiscal Data (I bonds). Refreshed automatically every weekday evening. Par yields are not APYs. Not investment advice.</p>') % E(D)
    def ago(r, k): return None if r.get(k) is None else round(r["y"] - r[k] / 100.0, 2)
    def mlinks(skip=None): return '<p class="links">' + " ".join('<a href="/%s">%s</a>' % (rslug(r["label"]), NAMES[r["label"]]) for r in curve if r["label"] != skip) + "</p>"
    curve_tbl = table(["Maturity", "Yield", "1 day", "1 month", "1 year"], [['<a href="/%s">%s</a>' % (rslug(r["label"]), NAMES[r["label"]]), p2(r["y"]), bp(r.get("d1")), bp(r.get("dm")), bp(r.get("dy"))] for r in curve])
    EXPL = [("yield-curve/", "Treasury yield curve"), ("10-year-vs-2-year-spread/", "10-year vs 2-year spread"), ("10-year-vs-3-month-spread/", "10-year vs 3-month spread"),
            ("treasury-vs-cd-rates/", "Treasuries vs CD rates"), ("i-bond-rate/", "I-bond rate"), ("tips-breakeven-inflation-rate/", "TIPS & breakeven inflation"), ("fed-funds-rate-vs-treasury-yields/", "Fed funds vs Treasury yields")]
    elinks = '<p class="links">' + " ".join('<a href="/%s">%s</a>' % (u, E(n)) for u, n in EXPL) + "</p>"
    cdmap = {"6M": ("m6", "6-month"), "1Y": ("m12", "1-year"), "5Y": ("m60", "5-year")}
    # ---- maturity pages
    for i, r in enumerate(curve):
        l = r["label"]; nm = NAMES[l]; y = r["y"]; m1, y1 = ago(r, "dm"), ago(r, "dy")
        items = [("Rates", "/rates/"), ("%s Treasury rate" % cap(nm), "/" + rslug(l))]
        title = "%s Treasury Rate Today: %s (%s close)" % (cap(nm), p2(y), Ds)
        desc = trunc("The %s Treasury yield was %s at the %s close: %s on the day, %s vs a month ago, %s vs a year ago. U.S. Treasury par yield curve data." % (nm, p2(y), D, bpt(r.get("d1")), bpt(r.get("dm")), bpt(r.get("dy"))), 158)
        faq = [("What is the %s Treasury rate today?" % nm, "The %s Treasury par yield was %s at the close on %s, per the U.S. Treasury daily par yield curve." % (nm, p2(y), D)),
               ("How has the %s Treasury yield changed?" % nm, "It moved %s on the day; about a month earlier it was %s and about a year earlier %s." % (bpt(r.get("d1")), p2(m1), p2(y1)))]
        if l in cdmap and F.get(cdmap[l][0]) is not None:
            cd = F[cdmap[l][0]]; faq.append(("Is a %s Treasury better than a %s CD?" % (nm, cdmap[l][1]), "At this snapshot the %s Treasury yields %s vs the FDIC national average %s CD rate of %.2f%% (%s). Treasury interest is exempt from state and local income tax; CDs carry FDIC insurance and can be bought at any amount. Individual banks may pay more than the average." % (nm, p2(y), cdmap[l][1], cd, datetime.date.fromisoformat(F["month"]).strftime("%B %Y") if F.get("month") else "FDIC")))
        faq.append(("What kind of security is the %s Treasury?" % nm, "The %s maturity is a %s. Treasury bills mature in a year or less, notes in 2 to 10 years and bonds in 20 or 30 years. All are backed by the full faith and credit of the U.S. government." % (nm, kind(l))))
        hist = [(d, v.get(l)) for d, v in days if v.get(l) is not None][:60]
        nb = [x for x in (curve[i - 1] if i else None, curve[i + 1] if i + 1 < len(curve) else None) if x]
        body = (crumbhtml(items) + "<h1>%s Treasury rate</h1>" % E(cap(nm)) +
                '<div class="card"><p class="mut" style="margin:0">%s %s par yield \u00b7 close of %s</p><p class="big">%s</p><p style="margin:0">%s on the day \u00b7 %s vs 1 month ago \u00b7 %s vs 1 year ago</p></div>' % (E(nm), E(kind(l)), E(D), p2(y), bp(r.get("d1")), bp(r.get("dm")), bp(r.get("dy"))) +
                '<div class="grid"><div class="st">About a month ago<b>%s</b></div><div class="st">About a year ago<b>%s</b></div>%s</div>' % (p2(m1), p2(y1), "".join('<div class="st"><a href="/%s">%s</a><b>%s</b><span class="mut">%s vs %s</span></div>' % (rslug(x["label"]), cap(NAMES[x["label"]]), p2(x["y"]), bpt(int(round((x["y"] - y) * 100))), nm) for x in nb)) +
                (("<h2>Recent %s closes</h2>" % E(nm)) + table(["Date", "Yield"], [[fdate(d, True), p2(v)] for d, v in hist]) if len(hist) > 1 else "") +
                "<h2>The full yield curve</h2>" + curve_tbl + faqhtml(faq) + "<h2>Other maturities</h2>" + mlinks(l) + "<h2>Explainers</h2>" + elinks +
                '<p><a class="btn" href="/">Open the yield curve chart and calculators</a></p>' + src)
        o.write(rslug(l), page(SITE, title, body, [faqld(faq), crumbs(base, items)]), desc)
    t = lambda l: C.get(l, {}).get("y")
    # ---- explainers
    def expl(u, nm, title, desc, inner, faq):
        items = [("Rates", "/rates/"), (nm, "/" + u)]
        o.write(u, page(SITE, title, crumbhtml(items) + inner + faqhtml(faq) + "<h2>Treasury rates by maturity</h2>" + mlinks() + "<h2>More explainers</h2>" + elinks + src, [faqld(faq), crumbs(base, items)]), desc)
    slope = t("10Y") - t("3M"); s102 = int(round((t("10Y") - t("2Y")) * 100)); s103 = int(round((t("10Y") - t("3M")) * 100))
    shape = "upward-sloping (normal)" if slope > 0.05 else ("inverted" if slope < -0.05 else "nearly flat")
    def spread_ago(a, b, k):
        ra, rb = C[a], C[b]
        if ra.get(k) is None or rb.get(k) is None: return None
        return int(round(((ra["y"] - ra[k] / 100.0) - (rb["y"] - rb[k] / 100.0)) * 100))
    expl("yield-curve/", "Yield curve", "Treasury Yield Curve Today (%s): %s" % (Ds, shape.split(" ")[0].capitalize()),
         trunc("The Treasury yield curve is %s on %s: 3-month %s, 2-year %s, 10-year %s, 30-year %s. Compare with a month and a year ago." % (shape, D, p2(t("3M")), p2(t("2Y")), p2(t("10Y")), p2(t("30Y"))), 158),
         "<h1>Treasury yield curve today</h1><div class=\"card\"><p style=\"margin:0\">On %s the curve is <b>%s</b>: %s separate the 3-month bill (%s) and the 10-year note (%s).</p></div>" % (E(D), shape, bpt(s103), p2(t("3M")), p2(t("10Y"))) +
         table(["Maturity", "Yield", "1 month ago", "1 year ago"], [['<a href="/%s">%s</a>' % (rslug(r["label"]), NAMES[r["label"]]), p2(r["y"]), p2(ago(r, "dm")), p2(ago(r, "dy"))] for r in curve]),
         [("What does the yield curve look like today?", "On %s the Treasury par yield curve is %s, running from %s at 1 month to %s at 30 years." % (D, shape, p2(t("1M")), p2(t("30Y")))),
          ("What is an inverted yield curve?", "The curve is inverted when short-term Treasuries yield more than long-term ones. A 10-year below the 3-month bill has preceded most U.S. recessions, though timing varies widely.")])
    for a, b, u, nm, sp in (("10Y", "2Y", "10-year-vs-2-year-spread/", "10-year vs 2-year spread", s102), ("10Y", "3M", "10-year-vs-3-month-spread/", "10-year vs 3-month spread", s103)):
        m_, y_ = spread_ago(a, b, "dm"), spread_ago(a, b, "dy")
        hist = [(d, int(round((v[a] - v[b]) * 100))) for d, v in days if v.get(a) is not None and v.get(b) is not None][:60]
        expl(u, cap(nm), "%s Treasury Spread Today: %s (%s)" % (nm.replace(" spread", "").replace("vs", "vs.").title().replace("Vs.", "vs."), bpt(sp), Ds),
             trunc("The %s Treasury spread is %s on %s (%s minus %s). A month ago it was %s and a year ago %s. %s" % (nm.replace(" spread", ""), bpt(sp), D, p2(t(a)), p2(t(b)), bpt(m_), bpt(y_), "The curve is inverted on this measure." if sp < 0 else "The curve is not inverted on this measure."), 158),
             "<h1>%s Treasury spread</h1><div class=\"card\"><p class=\"big\">%s</p><p style=\"margin:0\">%s %s minus %s %s, close of %s. %s</p></div>" % (E(cap(nm.replace(" spread", ""))), bpt(sp), NAMES[a], p2(t(a)), NAMES[b], p2(t(b)), E(D), "Negative = inverted." if sp < 0 else "Positive = not inverted.") +
             '<div class="grid"><div class="st">About a month ago<b>%s</b></div><div class="st">About a year ago<b>%s</b></div></div>' % (bpt(m_), bpt(y_)) +
             (("<h2>Recent closes</h2>" + table(["Date", NAMES[a], NAMES[b], "Spread"], [[fdate(d, True), p2(HS["days"][d][a]), p2(HS["days"][d][b]), bpt(s)] for d, s in hist])) if len(hist) > 1 else ""),
             [("What is the %s spread today?" % nm.replace(" spread", ""), "It is %s: the %s Treasury yields %s and the %s %s at the %s close." % (bpt(sp), NAMES[a], p2(t(a)), NAMES[b], p2(t(b)), D)),
              ("Why do people watch this spread?", "When it turns negative the yield curve is inverted, which has preceded most U.S. recessions. It also shows how much extra yield investors get for locking money up longer.")])
    if F:
        rows = [[lab, ("%.2f%%" % F[k]) if F.get(k) is not None else "\u2014", '<a href="/%s">%s</a>' % (rslug(l), p2(t(l))), bpt(int(round((t(l) - F[k]) * 100))) if F.get(k) is not None else "\u2014"] for l, (k, lab) in cdmap.items()]
        expl("treasury-vs-cd-rates/", "Treasuries vs CD rates", "Treasury Yields vs CD Rates Today: 6-Month, 1-Year & 5-Year (%s)" % Ds,
             trunc("1-year Treasury %s vs FDIC average 1-year CD %s; 5-year Treasury %s vs 5-year CD %s (%s). Compare taxes, liquidity and insurance." % (p2(t("1Y")), p2(F.get("m12")), p2(t("5Y")), p2(F.get("m60")), D), 158),
             "<h1>Treasury yields vs CD rates</h1>" + table(["Term", "FDIC national average CD", "Treasury yield", "Treasury advantage"], rows) +
             "<p>FDIC national averages are for %s (deposit-weighted averages across insured banks and credit unions; many banks pay more or less). Treasury yields are par yields at the %s close.</p>" % (E(fdate(F.get("month"))) if F.get("month") else "the latest month", E(D)),
             [("Do Treasuries pay more than CDs right now?", "Versus FDIC national averages, yes at every term shown: 6-month %s vs %s, 1-year %s vs %s, 5-year %s vs %s." % (p2(t("6M")), p2(F.get("m6")), p2(t("1Y")), p2(F.get("m12")), p2(t("5Y")), p2(F.get("m60"))) if all(F.get(k) is not None and t(l) > F[k] for l, (k, _) in cdmap.items()) else "It depends on the term; see the table above."),
              ("What else differs besides the rate?", "Treasury interest is exempt from state and local income tax and can be sold before maturity at market prices; CDs are FDIC-insured up to $250,000 per depositor per bank and usually charge an early-withdrawal penalty.")])
    if I:
        expl("i-bond-rate/", "I-bond rate", "I-Bond Rate %s: %.2f%% Composite (%.2f%% Fixed)" % (I.get("period", ""), I["composite"], I["fixed"]),
             trunc("Series I savings bonds bought %s earn %.2f%% for six months: %.2f%% fixed plus %.2f%% semiannual inflation. Compare with %s 1-year Treasury." % (I.get("period"), I["composite"], I["fixed"], I["semi"], p2(t("1Y"))), 158),
             "<h1>Current I-bond rate</h1><div class=\"card\"><p class=\"mut\" style=\"margin:0\">Issued %s</p><p class=\"big\">%.2f%%</p><p style=\"margin:0\">%.2f%% fixed + %.2f%% semiannual inflation rate (%.2f%% annualized). Prior period: %.2f%%.</p></div>" % (E(I.get("period")), I["composite"], I["fixed"], I["semi"], I["semi"] * 2, I["prior"]) +
             "<ul class=\"plain\"><li>%s</li><li>%s</li><li>%s</li><li>$10,000 per person per calendar year in electronic I-bonds; locked for 12 months; redeem before 5 years and you forfeit the last 3 months of interest.</li></ul>" % (E(I.get("fixedNote", "")), E(I.get("cpiNote", "")), E(I.get("older", ""))),
             [("What is the I-bond rate right now?", "I bonds issued %s earn a %.2f%% composite rate for their first six months, made of a %.2f%% fixed rate and a %.2f%% semiannual inflation rate (Treasury Fiscal Data)." % (I.get("period"), I["composite"], I["fixed"], I["semi"])),
              ("Is an I-bond better than a 1-year Treasury?", "On headline rate alone, the I-bond composite is %.2f%% vs %s for the 1-year Treasury at the %s close, but I-bonds are locked for 12 months, capped at $10,000 a year, and their inflation rate resets every six months." % (I["composite"], p2(t("1Y")), D))])
    if R.get("tips10") is not None:
        expl("tips-breakeven-inflation-rate/", "TIPS & breakeven inflation", "10-Year TIPS Yield & Breakeven Inflation Rate Today (%s)" % fdate(R.get("tips_date") or asof, True),
             trunc("The 10-year TIPS real yield is %s and the 10-year breakeven inflation rate is %s (10-year nominal %s minus real), %s." % (p2(R["tips10"]), p2(R.get("be10")), p2(t("10Y")), fdate(R.get("tips_date") or asof)), 158),
             "<h1>10-year TIPS yield and breakeven inflation</h1><div class=\"grid\"><div class=\"st\">10-year TIPS real yield<b>%s</b></div><div class=\"st\">10-year nominal Treasury<b>%s</b></div><div class=\"st\">Breakeven inflation<b>%s</b><span class=\"mut\">nominal minus real</span></div></div><p>Real yields from the U.S. Treasury daily par real yield curve, %s.</p>" % (p2(R["tips10"]), p2(t("10Y")), p2(R.get("be10")), E(fdate(R.get("tips_date") or asof))),
             [("What is the 10-year breakeven inflation rate?", "%s: the 10-year nominal Treasury yield (%s) minus the 10-year TIPS real yield (%s). It is the average annual inflation rate at which TIPS and regular Treasuries would earn the same." % (p2(R.get("be10")), p2(t("10Y")), p2(R["tips10"]))),
              ("TIPS or regular Treasuries?", "TIPS come out ahead if inflation averages more than the breakeven rate over the term; regular Treasuries win if it averages less.")])
    if R.get("effr") is not None:
        expl("fed-funds-rate-vs-treasury-yields/", "Fed funds vs Treasury yields", "Fed Funds Rate vs Treasury Yields Today: %.2f%%\u2013%.2f%% Target" % (R["ff_lo"], R["ff_hi"]),
             trunc("Fed funds target %.2f%%-%.2f%%, effective rate %s, SOFR %s vs 3-month bill %s, 2-year %s and 10-year %s (%s)." % (R["ff_lo"], R["ff_hi"], p2(R["effr"]), p2(R.get("sofr")), p2(t("3M")), p2(t("2Y")), p2(t("10Y")), D), 158),
             "<h1>Fed funds rate vs Treasury yields</h1>" + table(["Rate", "Level", "As of"], [["Fed funds target range", "%.2f%% \u2013 %.2f%%" % (R["ff_lo"], R["ff_hi"]), "\u2014"], ["Effective fed funds rate (EFFR)", p2(R["effr"]), fdate(R.get("effr_date"), True)], ["SOFR", p2(R.get("sofr")), fdate(R.get("sofr_date"), True)]] +
                   [['<a href="/%s">%s Treasury</a>' % (rslug(l), NAMES[l]), p2(t(l)), Ds] for l in ("1M", "3M", "6M", "1Y", "2Y", "10Y")]) +
             "<p>EFFR and SOFR: Federal Reserve Bank of New York. The New York Fed is not responsible for publication of the data by this site, does not endorse it and is not liable for its use.</p>",
             [("What is the fed funds rate today?", "The FOMC target range is %.2f%% to %.2f%%; the effective federal funds rate was %s on %s (New York Fed)." % (R["ff_lo"], R["ff_hi"], p2(R["effr"]), fdate(R.get("effr_date")))),
              ("How do Treasury yields compare with the fed funds rate?", "The 3-month bill yields %s and the 2-year %s versus the %s effective fed funds rate; when short Treasuries sit below fed funds, markets typically expect rate cuts." % (p2(t("3M")), p2(t("2Y")), p2(R["effr"])))])
    # ---- hub
    body = (crumbhtml([("Rates", "/rates/")]) + "<h1>Treasury rates today</h1><p>U.S. Treasury par yields at the %s close, from 1 month to 30 years.</p>" % E(D) + curve_tbl + "<h2>Explainers</h2>" + elinks + src)
    o.write("rates/", page(SITE, "Treasury Rates Today by Maturity: 1-Month to 30-Year (%s)" % Ds, body, [crumbs(base, [("Rates", "/rates/")])]),
            trunc("Current U.S. Treasury yields for all 13 maturities at the %s close: 3-month %s, 2-year %s, 10-year %s, 30-year %s, with daily, monthly and yearly changes." % (D, p2(t("3M")), p2(t("2Y")), p2(t("10Y")), p2(t("30Y"))), 158))
    prerender_home(p, h, TD, curve, C, F, I, elinks)
    return o.pages

def prerender_home(p, h, TD, curve, C, F, I, elinks):
    t = lambda l: C[l]["y"]; D = fdate(TD["asof"], True)
    if I:
        h = fill(h, "heroH1", "The 10-year pays %s. New I-bonds pay %.2f%%." % (p2(t("10Y")), I["composite"]))
        h = fill(h, "asof", E("Updated %s \u00b7 Yields at %s close \u00b7 I-bond rate for %s" % (fdate(TD["updated"], True), D, I.get("period"))))
    t10 = C["10Y"]; sp = int(round((t("10Y") - t("2Y")) * 100)); d1 = t10.get("d1")
    kp = [("10-year Treasury", p2(t("10Y")), "" if d1 is None else ("unchanged on the day" if d1 == 0 else ("+" if d1 > 0 else "\u2212") + "%d bp on the day" % abs(d1))),
          ("2-year Treasury", p2(t("2Y")), "10Y\u20132Y spread " + ("+" if sp >= 0 else "\u2212") + "%d bp" % abs(sp))]
    if I: kp.append(("New I-bond composite", "%.2f%%" % I["composite"], "%.2f%% fixed + %.2f%% inflation" % (I["fixed"], I["semi"] * 2)))
    kp.append(("FDIC average 5-year CD", p2(F.get("m60")), "FDIC national rate"))
    h = fill(h, "kpis", "".join('<div class="kpi"><span>%s</span><b>%s</b><em>%s</em></div>' % (E(a), E(b), E(c)) for a, b, c in kp))
    h = fill(h, "tbody", "".join("<tr><td><a href=\"/%s\">%s</a></td><td class='num'>%.2f%%</td><td>%s</td><td>%s</td><td class='hideM'>%s</td></tr>" % (rslug(r["label"]), r["label"], r["y"], bp(r.get("d1")), bp(r.get("dm")), bp(r.get("dy"))) for r in curve))
    h = fill(h, "recentBody", "".join("<tr><td>%s</td>%s</tr>" % (fdate(r[0], True), "".join("<td class='num'>%s</td>" % ("\u2014" if v is None else "%.2f" % v) for v in r[1:])) for r in TD.get("recent", [])))
    h = fill(h, "cdBody", "".join("<tr><td>%s</td><td class='num'>%s</td><td class='num'>%s</td></tr>" % (lab, p2(F.get(k)), p2(C.get(l, {}).get("y"))) for lab, k, l in (("6 months", "m6", "6M"), ("1 year", "m12", "1Y"), ("5 years", "m60", "5Y"))))
    if I:
        h = fill(h, "ibPill", E(I.get("period"))); h = fill(h, "ibBig", "%.2f%%" % I["composite"])
        h = fill(h, "ibSub", E("Composite rate for Series I bonds issued %s \u2014 %s from %.2f%% in the prior six months. %s" % (I.get("period"), "up" if I["composite"] > I["prior"] else "down", I["prior"], I.get("fixedNote", ""))))
    h = fill(h, "legDate", D)
    links = ('<section aria-label="Treasury rate pages"><h2>Treasury rates by maturity</h2><p class="links">' + " ".join('<a href="/%s">%s Treasury rate</a>' % (rslug(r["label"]), cap(NAMES[r["label"]])) for r in curve) +
             '</p><h2>Explainers</h2>' + elinks + '<p><a href="/rates/">All Treasury rate pages</a></p></section>')
    h = set_links(h, links, '<section aria-labelledby="faq">')
    open(p, "w", encoding="utf-8").write(h)
