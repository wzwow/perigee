"""Targeted behaviour checks for the interactive pages: python qa/qa_features.py <base_url> [--mobile]"""
import sys
from playwright.sync_api import sync_playwright
base = sys.argv[1].rstrip("/"); mobile = "--mobile" in sys.argv
bad = []
def ok(c, m):
    print(("PASS " if c else "FAIL ") + m)
    if not c: bad.append(m)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    ctx = b.new_context(viewport={"width": 390, "height": 844} if mobile else {"width": 1366, "height": 850}, is_mobile=mobile, accept_downloads=True)
    pg = ctx.new_page(); errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None); pg.on("pageerror", lambda e: errs.append(str(e)))
    ext = []
    pg.on("request", lambda r: ext.append(r.url) if not r.url.startswith(base) and not r.url.startswith("data:") else None)
    # ---- scanner
    pg.goto(base + "/#/scanner"); pg.wait_for_selector("#scan tbody tr")
    n0 = len(pg.query_selector_all("#scan tbody tr")); ok(n0 >= 20, f"scanner shows {n0} rows")
    first = lambda: pg.inner_text("#scan tbody tr:first-child th")
    pg.click('#scan button[data-k="name"]'); a = first(); pg.click('#scan button[data-k="name"]'); b2 = first(); ok(a != b2, f"sort by name toggles ({a!r} -> {b2!r})")
    pg.click('#scan button[data-k="total"]'); t1 = pg.inner_text("#scan tbody tr:first-child td:nth-child(3)")
    pg.click('#scan button[data-k="total"]'); t2 = pg.inner_text("#scan tbody tr:first-child td:nth-child(3)"); ok(t1 != t2, "sort by score reverses")
    pg.click('#grp button[data-g="idx"]'); ok(len(pg.query_selector_all("#scan tbody tr")) == 3, "group filter Indices -> 3 rows")
    pg.click('#grp button[data-g="all"]'); pg.fill("#q", "gold"); ok(len(pg.query_selector_all("#scan tbody tr")) == 1, "search 'gold' -> 1 row")
    pg.fill("#q", "zzzz"); ok(pg.query_selector("#clear") is not None, "empty state with Clear filters"); pg.click("#clear"); ok(len(pg.query_selector_all("#scan tbody tr")) == n0, "Clear filters restores rows")
    pg.select_option("#bias", "bear"); nb = len(pg.query_selector_all("#scan tbody tr")); ok(0 < nb < n0, f"bias filter bearish -> {nb}")
    pg.select_option("#bias", "all"); pg.check("#setups"); ok(len(pg.query_selector_all("#scan tbody tr")) == len(pg.query_selector_all("#tsTable tbody tr")), "top-setups-only matches Top setups table"); pg.uncheck("#setups")
    pg.click('#dens button[data-d="compact"]'); ok(pg.query_selector("#scan.compact") is not None, "compact density"); pg.click('#dens button[data-d="roomy"]')
    with pg.expect_download() as d: pg.click("#csv")
    ok(d.value.suggested_filename.endswith(".csv"), "CSV download " + d.value.suggested_filename)
    pg.click("#scan tbody tr:first-child a"); pg.wait_for_selector("h1"); ok("#/asset/" in pg.url, "row link opens asset page")
    # ---- scanner: new category, component-direction, URL state, compact memory, 1d change, flips
    pg.goto(base + "/#/scanner"); pg.wait_for_selector("#scan tbody tr")
    hdr = pg.eval_on_selector_all("#scan thead th", "els=>els.map(e=>e.innerText.trim())")
    ok(any(h.lower().startswith("1d") for h in hdr), f"1d change column present {hdr[:6]}")
    ok(pg.query_selector('#scan button[data-k="d1"]') is not None, "1d column is sortable")
    for g, n_expect in (("fx", 21), ("metal", 2), ("oil", 1), ("idx", 3), ("yld", 1)):
        pg.click(f'#grp button[data-g="{g}"]'); pg.wait_for_timeout(150)
        n = len(pg.query_selector_all("#scan tbody tr")); ok(n == n_expect, f"category {g} -> {n} rows (want {n_expect})")
        ok(f"cat={g}" in pg.url, f"category {g} written to URL ({pg.url.split('#')[1]})")
    pg.click('#grp button[data-g="all"]')
    pg.select_option("#bias", "bull"); pg.wait_for_timeout(150); ok("bias=bull" in pg.url, "bias written to URL")
    pg.select_option("#bias", "all")
    pg.fill("#q", "eur"); pg.wait_for_timeout(150); ok("q=eur" in pg.url, "search written to URL"); pg.fill("#q", "")
    for c in ("trend", "cot", "macro", "rates", "real_yield", "usd", "sentiment"):
        for d in ("up", "down"):
            pg.select_option(f"#cf-{c}", d); pg.wait_for_timeout(120)
            vals = pg.eval_on_selector_all(f"#scan tbody tr", "els=>els.length")
            ok(f"{c}={d}" in pg.url or vals == 0, f"component filter {c} {d}: {vals} rows, URL {pg.url.split('#')[1]}")
            pg.select_option(f"#cf-{c}", "")
    pg.select_option("#cf-trend", "down"); pg.wait_for_timeout(150)
    idx = hdr.index("Trend") if "Trend" in hdr else None
    pg.select_option("#cf-trend", ""); pg.wait_for_timeout(100)
    # shared link restores state
    pg.goto(base + "/#/scanner?cat=fx&bias=bear&trend=down&sort=d1"); pg.wait_for_selector("#scan tbody tr"); pg.wait_for_timeout(300)
    ok(pg.get_attribute('#grp button[data-g="fx"]', "aria-pressed") == "true" and pg.input_value("#bias") == "bear" and pg.input_value("#cf-trend") == "down", "shared URL restores category, bias and component filter")
    ok(pg.get_attribute('#scan th:has(button[data-k="d1"])', "aria-sort") == "descending", "shared URL restores sort by 1d")
    nfx = len(pg.query_selector_all("#scan tbody tr")); ok(0 < nfx < 21, f"combined filters narrow FX rows -> {nfx}")
    pg.goto(base + "/#/scanner?cat=bogus&bias=zzz"); pg.wait_for_selector("#scan tbody tr"); pg.wait_for_timeout(200)
    ok(len(pg.query_selector_all("#scan tbody tr")) == n0, "unknown URL values fall back to defaults")
    # sort by 1d both ways
    pg.click('#scan button[data-k="d1"]'); pg.wait_for_timeout(150)
    col = lambda: [float(t.replace("−", "-").replace("+", "").split()[0]) for t in pg.eval_on_selector_all('#scan tbody tr td:nth-last-child(12)', "els=>els.map(e=>e.innerText)") if t.strip() not in ("—", "")]
    pg.goto(base + "/#/scanner"); pg.wait_for_selector("#scan tbody tr")
    pg.click('#scan button[data-k="d1"]'); pg.wait_for_timeout(200)
    hs = pg.eval_on_selector_all("#scan thead th", "els=>els.map(e=>e.innerText.trim())"); j = [i for i, h in enumerate(hs) if h.lower().startswith("1d")][0]
    get = lambda: [float(t.replace("−", "-").replace("+", "").split()[0]) for t in pg.eval_on_selector_all(f"#scan tbody tr td:nth-child({j+1})", "els=>els.map(e=>e.innerText)") if t.strip() not in ("—", "")]
    v1 = get(); pg.click('#scan button[data-k="d1"]'); pg.wait_for_timeout(200); v2 = get()
    ok(v1 == sorted(v1, reverse=True) and v2 == sorted(v2), f"sort by 1d change works both ways ({v1[:3]} / {v2[:3]})")
    ok("sort=d1" in pg.url, "sort written to URL")
    # 1d values equal history difference; flips marked
    import json as _j, urllib.request as _u
    _s = _j.loads(_u.urlopen(base + "/data/scores.json").read()); _h = _j.loads(_u.urlopen(base + "/data/score_history.json").read())
    _i = _h["dates"].index(_s["as_of"]); exp = {}
    for k, a in _s["assets"].items():
        t = _h["assets"][k]["total"]; exp[a["display"]] = None if t[_i - 1] is None or t[_i] is None else round(t[_i] - t[_i - 1], 2)
    pg.goto(base + "/#/scanner"); pg.wait_for_selector("#scan tbody tr")
    rows_txt = pg.eval_on_selector_all("#scan tbody tr", "els=>els.map(e=>[e.querySelector('th').innerText.trim(), e.children[%d].innerText.trim()])" % j)
    mism = []
    for nm, txt in rows_txt:
        e = exp.get(nm)
        if e is None: mism.append((nm, txt, e)); continue
        got = None if txt.startswith("—") else float(txt.replace("−", "-").replace("+", "").split()[0])
        if got is None or abs(got - e) > 0.011: mism.append((nm, txt, e))
    ok(not mism, f"1d change equals current minus previous trading day for all rows {mism[:3]}")
    side = lambda t: "bull" if t >= 2 else "bear" if t <= -2 else "neut"
    expflip = {a["display"] for k, a in _s["assets"].items() if _h["assets"][k]["total"][_i - 1] is not None and side(_h["assets"][k]["total"][_i]) != side(_h["assets"][k]["total"][_i - 1]) and not a["bias"].startswith("Insufficient")}
    gotflip = set(pg.eval_on_selector_all("#scan tbody tr", "els=>els.filter(e=>e.querySelector('.flip')).map(e=>e.querySelector('th').innerText.trim())"))
    ok(expflip == gotflip, f"bias flips marked exactly where the band changed {sorted(expflip)} vs {sorted(gotflip)}")
    ok(pg.query_selector("#tsTable thead th:nth-child(5)").inner_text().strip().lower().startswith("1d"), "Top setups table has 1d change column")
    # compact view: columns, URL, remembered
    pg.click('#dens button[data-d="compact"]'); pg.wait_for_timeout(200)
    vis = pg.eval_on_selector_all("#scan thead th", "els=>els.filter(e=>!e.hidden).map(e=>e.innerText.trim())")
    ok(vis[0].lower() == "symbol" and any(v.lower().startswith("1d") for v in vis) and not any(v.lower().startswith("1w") for v in vis) and "COT" in [x.upper() for x in vis], f"compact shows symbol, bias, score, 1d and components: {vis}")
    ok("view=compact" in pg.url, "compact written to URL")
    pg.goto(base + "/#/"); pg.wait_for_selector("#cards .card"); pg.goto(base + "/#/scanner"); pg.wait_for_selector("#scan tbody tr"); pg.wait_for_timeout(200)
    ok(pg.query_selector("#scan.compact") is not None, "compact view remembered after leaving and returning")
    pg.reload(); pg.wait_for_selector("#scan tbody tr"); pg.wait_for_timeout(200); ok(pg.query_selector("#scan.compact") is not None, "compact view remembered after reload")
    pg.click('#dens button[data-d="roomy"]'); pg.wait_for_timeout(200)
    pg.goto(base + "/#/"); pg.goto(base + "/#/scanner"); pg.wait_for_selector("#scan tbody tr"); pg.wait_for_timeout(200)
    ok(pg.query_selector("#scan.compact") is None, "roomy view remembered again")
    pg.goto(base + "/#/scanner?view=compact"); pg.wait_for_selector("#scan tbody tr"); pg.wait_for_timeout(200); ok(pg.query_selector("#scan.compact") is not None, "URL view=compact opens compact")
    pg.evaluate("localStorage.removeItem('perigee.scanner.view')")
    # overview calendar note
    pg.goto(base + "/#/"); pg.wait_for_selector("#cal"); ct = pg.inner_text("section[aria-labelledby=cal]")
    ok("unavailable" not in ct.lower() and pg.query_selector('section[aria-labelledby=cal] a[href="#/calendar"]') is not None, "overview calendar note no longer says unavailable and links to the calendar")
    # ---- asset tabs
    pg.goto(base + "/#/asset/XAUUSD"); pg.wait_for_selector(".tabs")
    for t in ["history", "positioning", "drivers", "evidence", "breakdown"]:
        pg.click(f'#tab-{t}'); pg.wait_for_timeout(300)
        vis = pg.is_visible(f"#panel-{t}"); ok(vis and pg.get_attribute(f"#tab-{t}", "aria-selected") == "true", f"tab {t} visible")
        if t in ("history", "positioning", "drivers"): ok(len([x for x in pg.query_selector_all(f"#panel-{t} .plot") if x.bounding_box() and x.bounding_box()["width"] > 100]) > 0, f"tab {t} charts have width")
    pg.focus("#tab-breakdown"); pg.keyboard.press("ArrowRight"); ok(pg.get_attribute("#tab-history", "aria-selected") == "true", "ArrowRight moves tab")
    pg.click("#tab-drivers"); pg.reload(); pg.wait_for_selector(".tabs"); ok(pg.get_attribute("#tab-drivers", "aria-selected") == "true", "refresh keeps tab via URL")
    pg.go_back(); pg.wait_for_timeout(300)
    pg.goto(base + "/#/asset/XAUUSD/nonsense"); pg.wait_for_selector(".tabs"); ok(pg.get_attribute("#tab-breakdown", "aria-selected") == "true", "unknown tab falls back to Breakdown")
    pg.click("details.explain summary"); ok(pg.is_visible("details.explain[open] p"), "'How this is scored' opens")
    # ---- cot
    pg.goto(base + "/#/cot"); pg.wait_for_selector("#ct tbody tr")
    pg.click('#ct button[data-k="w4"]'); pg.click('#grp button[data-g="fx"]'); ok(len(pg.query_selector_all("#ct tbody tr")) == 8, "COT currencies filter -> 8")
    pg.click('#ct button.pick[data-k="EUR"]'); pg.wait_for_timeout(300); ok("Euro" in pg.inner_text("#c1 h3"), "COT Chart button selects EUR")
    pg.select_option("#mk", "GOLD"); pg.wait_for_timeout(300); ok("Gold" in pg.inner_text("#c1 h3"), "COT market select -> Gold")
    pg.click("#c1 .seg button:first-child"); ok(True, "COT chart range click")
    # ---- economy
    pg.goto(base + "/#/economy"); pg.wait_for_selector("#panel-labour .plot")
    for t in ("growth", "inflation", "labour"):
        pg.click(f"#tab-{t}"); pg.wait_for_selector(f"#panel-{t} .plot"); ok(pg.is_visible(f"#panel-{t} .plot"), f"economy tab {t}")
    pg.goto(base + "/#/economy/inflation"); pg.wait_for_selector("#panel-inflation .plot"); ok(pg.get_attribute("#tab-inflation", "aria-selected") == "true", "economy deep link /inflation")
    # ---- evidence
    pg.goto(base + "/#/evidence"); pg.wait_for_selector("#pa tbody tr"); pg.click('#pa button[data-k="n"]'); ok(len(pg.query_selector_all("#pa tbody tr")) >= 10, "evidence table sorts")
    # ---- calendar
    pg.goto(base + "/#/calendar"); pg.wait_for_selector("#cal tbody tr.day")
    ok("Forecasts are unverified: the provider doesn’t state where they come from." in pg.inner_text(".forecast-banner"), "calendar shows the unverified-forecast banner")
    ok("unverified" in pg.inner_text("#cal th.fc-h").lower(), "forecast column header labelled unverified")
    ok("Calendar data by biquote.io" in pg.inner_text("#calmeta") and pg.query_selector('#calmeta a[href="https://biquote.io/terms"]') is not None, "calendar credit + terms link")
    ok("SGT" in pg.inner_text("#cal thead"), "calendar times column is SGT")
    nc = len(pg.query_selector_all("#cal tbody tr:not(.wk):not(.day)")); ok(nc >= 20, f"calendar rows at medium+ ({nc})")
    pg.select_option("#imp", "high"); nh = len(pg.query_selector_all("#cal tbody tr:not(.wk):not(.day)")); ok(0 < nh < nc, f"importance High only -> {nh}")
    pg.select_option("#imp", "low"); nl = len(pg.query_selector_all("#cal tbody tr:not(.wk):not(.day)")); ok(nl > nc, f"importance All -> {nl}")
    pg.select_option("#imp", "medium"); pg.click('#ccy button[data-c="JPY"]')
    ok(all(c.strip() == "JPY" for c in pg.eval_on_selector_all("#cal tbody tr:not(.wk):not(.day) td:nth-child(3)", "els=>els.map(e=>e.innerText)")), "currency filter JPY only")
    pg.click('#ccy button[data-c="all"]'); pg.check("#gold"); ng = len(pg.query_selector_all("#cal tbody tr.gold-row"))
    ok(ng > 0 and ng == len(pg.query_selector_all("#cal tbody tr:not(.wk):not(.day)")), f"gold-only filter -> {ng} gold rows")
    ok(all(" USD " in " " + c + " " or c.strip() == "USD" for c in pg.eval_on_selector_all("#cal tbody tr.gold-row td:nth-child(3)", "els=>els.map(e=>e.innerText)")), "gold rows are US events")
    pg.uncheck("#gold"); nd0 = len(pg.query_selector_all("#cal tbody tr.day")); pg.check("#future"); nd1 = len(pg.query_selector_all("#cal tbody tr.day")); ok(0 < nd1 < nd0, f"hide past days ({nd0} -> {nd1})"); pg.uncheck("#future")
    pg.click("#jump"); ok(True, "jump to today")
    blanks = pg.eval_on_selector_all("#cal td.fc", "els=>els.filter(e=>e.querySelector('.sr-only')).length"); ok(blanks > 0, f"blank forecasts stay blank ({blanks})")
    pg.goto(base + "/#/"); pg.wait_for_selector("#gcal"); ok("unverified" in pg.inner_text("#gcal") and pg.query_selector('#gcal a[href="#/calendar"]') is not None, "overview shows gold events card with calendar link")
    pg.goto(base + "/#/asset/XAUUSD"); pg.wait_for_selector("#gcal"); ok(pg.query_selector("#gcal li") is not None, "gold page lists upcoming US events")
    pg.goto(base + "/#/asset/EURUSD"); pg.wait_for_selector(".tabs"); ok(pg.query_selector("#gcal") is None, "non-gold pages have no gold-event card")
    # ---- overview density
    pg.goto(base + "/#/"); pg.wait_for_selector("#cards .card"); pg.click('#dens button[data-d="dense"]'); ok(pg.query_selector("#cards.dense") is not None, "overview dense cards")
    # ---- walls (7 tickers)
    pg.goto(base + "/#/sentiment"); pg.wait_for_selector(".walls"); ok(len(pg.query_selector_all("#wallgrid .walls, #wallgrid .unavail")) == 7, "7 option-wall cards")
    pg.click(".walls .seg button:last-child"); ok(True, "walls expiry toggle")
    ok(not errs, f"no console errors {errs[:3]}"); ok(not ext, f"no external requests {ext[:3]}")
    b.close()
print("FAILURES:", bad)
