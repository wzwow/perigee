"""python -m scoring.run  ->  data/scores.json, data/score_history.json, data/score_live_log.json"""
from __future__ import annotations
import json, sys, datetime as dt
import numpy as np
import pandas as pd
from . import METHOD_VERSION, assets as A
from .engine import Engine, Missing
from .inputs import DATA
from .util import bias_label, MIN_COVERAGE

SETUP_MIN_ABS = 2.0


def _f(x, nd=2):
    if x is None:
        return None
    try:
        if isinstance(x, (pd.Timestamp, dt.date)):
            return pd.Timestamp(x).strftime("%Y-%m-%d")
        if pd.isna(x):
            return None
        return round(float(x), nd)
    except (TypeError, ValueError):
        return str(x)


def _inputs_row(c, d):
    row = c.inputs.loc[d] if d in c.inputs.index else pd.Series(dtype=float)
    # AAII raw values are members-only content: only the derived score may be published, never the raw reading
    return {k: _f(v, 4) for k, v in row.items() if not k.startswith("aaii.")}


def current_snapshot(eng: Engine, res: dict, d: pd.Timestamp) -> dict:
    assets = {}
    for name, r in res.items():
        comps = {}
        missing = []
        for cname, w in r["weights"].items():
            c = r["comps"].get(cname)
            if c is None or isinstance(c, Missing):
                if w == 0:
                    continue          # reference-only component that is also unavailable: nothing to report
                reason = c.reason if c is not None else "not defined"
                missing.append({"component": cname, "weight": w, "reason": reason})
                continue
            s = c.score.get(d, np.nan)
            if pd.isna(s):
                if w == 0:
                    continue
                obs = c.obs.dropna()
                last_obs = obs.loc[:d].iloc[-1] if len(obs.loc[:d]) else None
                why = "stale: latest usable observation older than the allowed age" if last_obs is not None else "insufficient history / no data yet"
                missing.append({"component": cname, "weight": w, "reason": why, "last_observation": _f(last_obs)})
                continue
            wf = c.weight_factor.get(d, 1.0) if c.weight_factor is not None else 1.0
            ob = c.obs.get(d)
            comps[cname] = {
                "score": _f(s), "weight": w, "effective_weight": _f(w * wf, 4), "as_of": _f(ob),
                "age_days": int((d - ob).days) if pd.notna(ob) else None,
                "inputs": _inputs_row(c, d), "note": c.note, "reference_only": bool(w == 0),
                "sources": [x.asdict() for x in c.srcs],
            }
        tot, cov, agr = r["total"].get(d, np.nan), r["coverage"].get(d, np.nan), r["agreement"].get(d, np.nan)
        flags = []
        if any(s["terms_risk"] for c in comps.values() for s in c["sources"]):
            flags.append("uses_terms_risk_source(Yahoo/Cboe/AAII): derived scores only, do not republish raw data")
        if r["cls"] == "metal" and r["label"].startswith(("Gold", "Silver")):
            flags.append("price is COMEX front-month futures (roll gaps), not spot")
        if cov < MIN_COVERAGE:
            flags.append(f"coverage {cov:.0%} below {MIN_COVERAGE:.0%}: no bias / excluded from Top Setups")
        assets[name] = {
            "name": r["label"], "class": r["cls"], "total": _f(tot), "bias": bias_label(None if pd.isna(tot) else tot, cov),
            "coverage": _f(cov, 3), "agreement": _f(agr, 3), "components": comps, "missing": missing, "flags": flags,
        }
    return assets


def top_setups(assets: dict, n=10) -> list:
    rows = []
    for name, a in assets.items():
        if a["total"] is None or a["coverage"] is None or a["coverage"] < MIN_COVERAGE or abs(a["total"]) < SETUP_MIN_ABS:
            continue
        strength = abs(a["total"]) * (a["agreement"] or 0)
        rows.append({"asset": name, "direction": "LONG" if a["total"] > 0 else "SHORT", "total": a["total"], "bias": a["bias"],
                     "agreement": a["agreement"], "coverage": a["coverage"], "setup_strength": round(strength, 2),
                     "drivers": sorted(((c, v["score"]) for c, v in a["components"].items() if not v.get("reference_only")), key=lambda t: -abs(t[1]))[:3]})
    rows.sort(key=lambda r: -r["setup_strength"])
    for i, r in enumerate(rows, 1):
        r["rank"] = i
        r["drivers"] = [{"component": c, "score": s} for c, s in r["drivers"]]
    return rows[:n]


def history(eng: Engine, res: dict) -> dict:
    dates = [d.strftime("%Y-%m-%d") for d in eng.cal]
    # first date at which at least one asset has a defined score
    out = {}
    for name, r in res.items():
        out[name] = {
            "total": [_f(x) for x in r["total"]], "coverage": [_f(x, 3) for x in r["coverage"]],
            "components": {c: [_f(x) for x in r["scores"][c]] for c in r["scores"].columns},
        }
    return {"dates": dates, "assets": out}


def main(argv=None):
    eng = Engine()
    res = eng.run_all()
    d = eng.end
    assets = current_snapshot(eng, res, d)
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    snap = {
        "method_version": METHOD_VERSION, "generated_at": now, "as_of": d.strftime("%Y-%m-%d"),
        "scale": "-10 (max bearish) .. +10 (max bullish); bias: >=5 Strong Bullish, >=2 Bullish, (-2,2) Neutral, <=-2 Bearish, <=-5 Strong Bearish; coverage<60% => Insufficient data",
        "disclaimer": "Research tool, not investment advice. See docs/SCORING.md.",
        "top_setups": top_setups(assets), "assets": assets,
    }
    (DATA / "scores.json").write_text(json.dumps(snap, indent=1, ensure_ascii=False))
    hist = history(eng, res)
    hist.update({"method_version": METHOD_VERSION, "generated_at": now, "kind": "reconstructed point-in-time backfill",
                 "note": "Reconstructed from current-vintage data using only information public at each date (COT +4d, macro lags, prices at close). Macro/GDP values are later-revised vintages -> mild look-ahead; see docs/SCORING.md."})
    (DATA / "score_history.json").write_text(json.dumps(hist, separators=(",", ":"), ensure_ascii=False))
    # live log: what was actually computed on this run (true point-in-time record, appended going forward)
    p = DATA / "score_live_log.json"
    log = json.loads(p.read_text()) if p.exists() else []
    log = [e for e in log if e["as_of"] != snap["as_of"]]
    log.append({"as_of": snap["as_of"], "computed_at": now, "method_version": METHOD_VERSION,
                "totals": {k: v["total"] for k, v in assets.items()}, "biases": {k: v["bias"] for k, v in assets.items()}})
    p.write_text(json.dumps(log, indent=1))
    print_summary(snap, hist)


def print_summary(snap, hist):
    print(f"scores as of {snap['as_of']}  (method v{snap['method_version']})")
    print(f"{'asset':<8}{'total':>7}  {'bias':<17}{'cov':>5}{'agree':>7}  components")
    for k, a in snap["assets"].items():
        comps = " ".join(f"{c}={v['score']:+.1f}" for c, v in a["components"].items())
        miss = ",".join(m["component"] for m in a["missing"])
        t = "n/a" if a["total"] is None else f"{a['total']:+.2f}"
        print(f"{k:<8}{t:>7}  {a['bias']:<17}{(a['coverage'] or 0):>5.0%}{(a['agreement'] or 0):>7.0%}  {comps}  | missing: {miss}")
    print("\nTop setups:")
    for r in snap["top_setups"][:5]:
        print(f"  #{r['rank']} {r['asset']:<7}{r['direction']:<6}total {r['total']:+.2f} strength {r['setup_strength']:.2f} agreement {r['agreement']:.0%}")
    d = hist["dates"]
    first = {k: next((d[i] for i, x in enumerate(v["total"]) if x is not None), None) for k, v in hist["assets"].items()}
    print(f"\nhistory: {d[0]} .. {d[-1]} ({len(d)} weekdays); first scored date XAUUSD={first.get('XAUUSD')}, EURUSD={first.get('EURUSD')}, SPX={first.get('SPX')}")


if __name__ == "__main__":
    main(sys.argv[1:])
