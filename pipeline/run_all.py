"""Run every fetcher and print a summary table:  python -m pipeline.run_all [--only cot,fred,...] [--score]
--score additionally runs the scoring step (python -m scoring.run) after a full fetch."""
import sys, time, traceback
from . import cot, aaii, cboe, fred, policy_rates, gpr, prices, options_chain, national_macro, econ_calendar
from .common import last_value, failed, write_record, DATA
import json

MODULES = {"cot": cot, "aaii": aaii, "cboe": cboe, "policy": policy_rates, "gpr": gpr,
           "prices": prices, "options": options_chain, "fred": fred, "national": national_macro, "calendar": econ_calendar}


def main(argv):
    only = None
    if "--only" in argv:
        only = argv[argv.index("--only") + 1].split(",")
    allrecs = []
    for k, m in MODULES.items():
        if only and k not in only:
            continue
        t = time.time()
        try:
            recs = m.run()
        except Exception as e:  # noqa: BLE001  module-level crash -> record, never abort the run
            traceback.print_exc()
            recs = [failed(f"{k}_module", f"{k} module crashed", k, "", e)]
            write_record(recs[0], "errors")
        print(f"[{k}] {len(recs)} series in {time.time()-t:.0f}s", flush=True)
        allrecs += recs
    print()
    hdr = f"{'series_id':<30}{'status':<9}{'n':>6}  {'as-of':<11}{'latest':>14}  note"
    print(hdr); print("-" * len(hdr))
    for r in allrecs:
        d, v = last_value(r)
        vs = f"{v:,.3f}".rstrip("0").rstrip(".") if isinstance(v, (int, float)) else ("" if v is None else str(v))
        note = (r.get("error") or "")[:60] if r["status"] in ("error", "missing") else ""
        print(f"{r['series_id']:<30}{r['status']:<9}{len(r['values']):>6}  {str(r['source_asof'] or '-'):<11}{vs:>14}  {note}")
    from collections import Counter
    c = Counter(r["status"] for r in allrecs)
    print("\nTOTAL:", dict(c))
    if "--score" in argv and not only:
        print("\n--- scoring ---", flush=True)
        from scoring import run as score_run
        score_run.main([])
    DATA.mkdir(exist_ok=True)
    (DATA / "_manifest.json").write_text(json.dumps([{k: r[k] for k in ("series_id", "status", "source_asof", "fetched_at", "source_name", "source_url", "error", "terms_risk")} for r in allrecs], indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
