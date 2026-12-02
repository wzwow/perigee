"""Screenshot + console-error check:  python -m sitegen.shoot [base_url]   (needs playwright + a Chrome/Chromium)
Serves nothing itself: start `python -m http.server -d site 8765` first. Writes preview/*.png (folder name is deliberately not 'screenshots/')."""
import sys, shutil
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8765"
OUT = Path(__file__).resolve().parent.parent / "preview"
OUT.mkdir(exist_ok=True)
VIEWS = [("overview", "#/"), ("gold", "#/asset/XAUUSD"), ("eurusd", "#/asset/EURUSD"), ("spx", "#/asset/SPX"), ("macro", "#/macro"), ("sentiment", "#/sentiment"), ("method", "#/method")]
chrome = shutil.which("google-chrome") or shutil.which("chromium")


def main():
    problems = []
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=chrome, headless=True)
        for tag, w, h in (("desktop", 1360, 900), ("mobile", 390, 844)):
            ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1 if tag == "desktop" else 2, timezone_id="Asia/Singapore", locale="en-GB")
            pg = ctx.new_page()
            pg.on("console", lambda m: m.type in ("error", "warning") and problems.append(f"[{tag}] console {m.type}: {m.text}"))
            pg.on("pageerror", lambda e: problems.append(f"[{tag}] pageerror: {e}"))
            pg.on("requestfailed", lambda r: problems.append(f"[{tag}] request failed: {r.url}"))
            pg.on("request", lambda r: not r.url.startswith(BASE) and not r.url.startswith("data:") and problems.append(f"[{tag}] EXTERNAL request: {r.url}"))
            for name, hash_ in VIEWS:
                if tag == "mobile" and name not in ("overview", "gold", "macro"):
                    continue
                pg.goto(BASE + "/" + hash_ if hash_ == "#/" else BASE + "/" + hash_)
                pg.wait_for_selector("main h1", timeout=15000)
                pg.wait_for_timeout(700)
                ov = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                if ov > 1:
                    problems.append(f"[{tag}] {name}: horizontal overflow {ov}px")
                if tag == "mobile":
                    pg.screenshot(path=str(OUT / f"{name}-{tag}.png"), full_page=True, clip={"x": 0, "y": 0, "width": w, "height": 2400})
                else:
                    pg.screenshot(path=str(OUT / f"{name}-{tag}.png"), full_page=True)
            ctx.close()
        b.close()
    print("\n".join(problems) or "no console errors, failed or external requests, no horizontal overflow")


main()
