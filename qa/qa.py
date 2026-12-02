"""Click-everything QA:  python qa/qa.py <base_url> [--mobile]
Visits every route, clicks every button / tab / filter / sort / select / checkbox / card link, reloads each route (deep link),
checks keyboard focus, console errors, failed requests and external hosts. Prints a report; exit 1 on failures."""
import sys, re, json
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

BASE = sys.argv[1].rstrip("/") + "/"
MOBILE = "--mobile" in sys.argv
problems, stats = [], {"clicks": 0, "routes": 0, "links": 0}


def main():
    host = urlparse(BASE).netloc
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path="/usr/bin/google-chrome", headless=True)
        ctx = b.new_context(viewport={"width": 390, "height": 844} if MOBILE else {"width": 1360, "height": 900}, is_mobile=MOBILE, has_touch=MOBILE,
                            timezone_id="Asia/Singapore", locale="en-GB")
        pg = ctx.new_page()
        cur = {"r": ""}
        pg.on("console", lambda m: m.type == "error" and problems.append(f"[{cur['r']}] console error: {m.text[:200]}"))
        pg.on("pageerror", lambda e: problems.append(f"[{cur['r']}] pageerror: {str(e)[:200]}"))
        pg.on("requestfailed", lambda r: None if "ERR_ABORTED" in str(r.failure) else problems.append(f"[{cur['r']}] request failed ({r.failure}): {r.url}"))
        pg.on("response", lambda r: r.status >= 400 and problems.append(f"[{cur['r']}] HTTP {r.status}: {r.url}"))
        pg.on("request", lambda r: urlparse(r.url).netloc not in (host, "") and not r.url.startswith("data:") and problems.append(f"[{cur['r']}] EXTERNAL request: {r.url}"))

        def go(hash_):
            cur["r"] = hash_ or "#/"
            pg.goto(BASE + hash_)
            pg.wait_for_selector("main h1", timeout=15000)
            pg.wait_for_timeout(500)

        def overflow():
            return pg.evaluate("document.documentElement.scrollWidth") - (390 if MOBILE else 1360)

        # ---- discover routes
        go("")
        routes = ["#/", "#/macro", "#/sentiment", "#/method"] + [h for h in {a.get_attribute("href") for a in pg.query_selector_all("a[href^='#/']")} if h not in ("#/",)]
        EXTRA_ALL = ("#/calendar", "#/cot", "#/scanner", "#/evidence", "#/economy", "#/economy/growth", "#/economy/inflation", "#/asset/XAUUSD/history", "#/asset/XAUUSD/positioning", "#/asset/XAUUSD/drivers", "#/asset/XAUUSD/evidence")
        extra = [h for h in EXTRA_ALL if h not in routes]
        # asset routes from scores
        keys = pg.evaluate("fetch('data/scores.json').then(r=>r.json()).then(j=>Object.keys(j.assets))")
        routes = list(dict.fromkeys(routes + [f"#/asset/{k}" for k in keys] + extra))
        seen = set()
        for r in routes:
            if r in seen: continue
            seen.add(r)
            go(r if r != "#/" else "")
            stats["routes"] += 1
            # deep link + refresh
            pg.reload(); pg.wait_for_selector("main h1", timeout=15000)
            if pg.evaluate("location.hash") != (r if r != "#/" else pg.evaluate("location.hash")):
                problems.append(f"[{r}] hash changed on reload")
            if overflow() > 1: problems.append(f"[{r}] horizontal overflow {overflow()}px")
            if not pg.query_selector("h1"): problems.append(f"[{r}] no h1")
            if "Research tool" not in pg.inner_text(".disc-bar") or "Not financial advice" not in pg.inner_text("footer"): problems.append(f"[{r}] disclaimer missing")
            if "Couldn’t load" in pg.inner_text("main"): problems.append(f"[{r}] error panel shown")
        # ---- interactions on each route (only the representative asset routes in full; all assets get a light pass)
        full = ["#/", "#/macro", "#/sentiment", "#/method", "#/asset/XAUUSD", "#/asset/EURUSD", "#/asset/SPX", "#/asset/US10Y", "#/asset/WTI"] + list(EXTRA_ALL)
        for r in full:
            if r not in routes: continue
            go(r if r != "#/" else "")
            pg.reload() if False else None
            sel = "main button, main select, main input[type=checkbox], main input[type=range], main summary"
            n = len(pg.query_selector_all(sel))
            i = 0
            while i < n:
                els = pg.query_selector_all(sel)
                if i >= len(els): break
                el = els[i]; i += 1
                try:
                    tag = el.evaluate("e=>e.tagName"); label = (el.inner_text() or el.get_attribute("aria-label") or el.get_attribute("data-k") or tag)[:30].replace("\n", " ")
                    if not el.is_visible(): continue
                    el.scroll_into_view_if_needed(timeout=2000)
                    if tag == "SELECT":
                        for o in el.evaluate("e=>[...e.options].map(o=>o.value)"):
                            el.select_option(o); pg.wait_for_timeout(120); stats["clicks"] += 1
                    elif tag == "INPUT":
                        el.click(timeout=2000); pg.wait_for_timeout(80); el.click(timeout=2000); stats["clicks"] += 2
                    else:
                        el.click(timeout=2000); pg.wait_for_timeout(120); stats["clicks"] += 1
                    # clicking may re-render; make sure the page is still healthy
                    if pg.evaluate("location.hash") not in (pg.evaluate("location.hash"),): pass
                    if "Couldn’t load" in pg.inner_text("main"): problems.append(f"[{r}] error panel after clicking '{label}'")
                    if not pg.url.startswith(BASE): problems.append(f"[{r}] left site after '{label}'")
                    if ("#/" + r.lstrip("#/")) != pg.evaluate("location.hash") and r != "#/" and not pg.evaluate("location.hash").startswith("#/"):
                        go(r)
                    n = len(pg.query_selector_all(sel))
                except Exception as e:  # noqa: BLE001
                    problems.append(f"[{r}] could not click '{label}': {str(e).splitlines()[0][:120]}")
            # chart hover + keyboard
            plots = [x for x in pg.query_selector_all(".chart .plot") if x.is_visible()]
            if plots:
                plots[0].scroll_into_view_if_needed(); bb = plots[0].bounding_box()
                if bb:
                    pg.mouse.move(bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2); pg.wait_for_timeout(150)
                    if not pg.query_selector(".chart .tip:not([hidden])"): problems.append(f"[{r}] chart hover tooltip not shown")
                plots[0].focus(); pg.keyboard.press("ArrowLeft"); pg.wait_for_timeout(100)
                if not pg.query_selector(".chart .tip:not([hidden])"): problems.append(f"[{r}] chart keyboard tooltip not shown")
        # ---- every internal link on key pages navigates and shows an h1
        for r in ["", "#/macro", "#/sentiment", "#/method", "#/asset/XAUUSD"]:
            go(r)
            hrefs = list(dict.fromkeys(a.get_attribute("href") for a in pg.query_selector_all("a[href]")))
            for h in hrefs:
                stats["links"] += 1
                if h.startswith("#/"):
                    go(h)
                elif h.startswith("http"):
                    if urlparse(h).netloc != host:
                        # external links must open in new tab with rel noopener
                        a = pg.query_selector(f"a[href='{h}']")
                        if a and ("noopener" not in (a.get_attribute("rel") or "") or a.get_attribute("target") != "_blank"):
                            problems.append(f"[{r}] external link without target/rel: {h[:70]}")
            go(r)
        # ---- browser back/forward
        go(""); pg.click("a.sc-card >> nth=0"); pg.wait_for_function("location.hash.startsWith('#/asset')"); pg.wait_for_timeout(900); h1 = pg.inner_text("main h1")
        pg.go_back(); pg.wait_for_timeout(700)
        if pg.evaluate("location.hash") not in ("", "#/", "#"): problems.append("back did not return to overview")
        pg.go_forward(); pg.wait_for_function("location.hash.startsWith('#/asset')"); pg.wait_for_timeout(700)
        if pg.inner_text("main h1") != h1: problems.append("forward did not return to asset")
        # ---- keyboard: tab order reaches skip link, nav, then content with a visible focus ring
        go(""); pg.keyboard.press("Tab"); first = pg.evaluate("document.activeElement.className")
        if "skip" not in first: problems.append("first Tab stop is not the skip link")
        pg.keyboard.press("Enter"); pg.wait_for_timeout(100)
        seen_focus = set()
        for _ in range(12):
            pg.keyboard.press("Tab"); seen_focus.add(pg.evaluate("document.activeElement.tagName+'.'+document.activeElement.className"))
            ow = pg.evaluate("getComputedStyle(document.activeElement).outlineStyle")
            if ow == "none" and pg.evaluate("document.activeElement.tagName") not in ("BODY",): problems.append("focused element has no outline: " + pg.evaluate("document.activeElement.outerHTML.slice(0,80)"))
        # ---- unknown routes
        go("#/nope"); 
        go("#/asset/NOPE")
        if "Unknown" not in pg.inner_text("main h1"): problems.append("unknown asset page not handled")
        b.close()
    print(json.dumps(stats), "viewport:", "mobile" if MOBILE else "desktop")
    uniq = list(dict.fromkeys(problems))
    print("\n".join(uniq) if uniq else "QA PASS: no problems")
    sys.exit(1 if uniq else 0)


main()
