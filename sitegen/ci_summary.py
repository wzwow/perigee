"""Print a per-source result table (Markdown) from data/_manifest.json — used for the GitHub Actions job summary."""
import json
from collections import defaultdict
from pathlib import Path

man = json.loads((Path(__file__).resolve().parent.parent / "data" / "_manifest.json").read_text())


def group(sid):
    for p, g in (("cot_", "CFTC COT"), ("aaii", "AAII"), ("cboe_", "Cboe put/call + VIX"), ("policy_", "BIS policy rates"), ("gpr_", "GPR"),
                 ("price_", "Yahoo prices"), ("options_", "Yahoo options"), ("fred_", "FRED"), ("eurostat_", "Eurostat"), ("ons_", "ONS"), ("calendar_", "Economic calendar (biquote)")):
        if sid.startswith(p):
            return g
    return "other"


by = defaultdict(lambda: defaultdict(int))
errs = defaultdict(list)
for m in man:
    g = group(m["series_id"])
    by[g][m["status"]] += 1
    if m["status"] in ("error", "missing") and m.get("error"):
        errs[g].append(f"{m['series_id']}: {str(m['error'])[:110]}")
print("### Source results\n\n| source | ok | delayed | missing/error |\n|---|---|---|---|")
for g, c in by.items():
    print(f"| {g} | {c['ok']} | {c['delayed']} | {c['missing'] + c['error']} |")
for g, e in errs.items():
    print(f"\n**{g} errors**\n" + "\n".join(f"- `{x}`" for x in e[:6]))
