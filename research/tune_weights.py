"""Walk-forward / held-out tuning of component weights.   python -m research.tune_weights

Everything here uses the *reconstructed point-in-time component scores* that the engine already produces (COT lagged to release,
macro lagged to typical publication, prices at close; macro values are later-revised vintages = mild look-ahead, noted in the docs).
We only re-weight those components; component formulas are not touched.

Design (fixed BEFORE looking at results):
  * Parameters: one non-negative weight per available component of an asset group, summing to the group's free weight (1 - retail 0.10
    for FX/metals, which stays reserved for the unavailable retail component so coverage rules are unchanged). Grid step 0.05.
  * Objective: mean over assets in the group and over horizons {5, 20, 60} weekdays of the time-series Spearman rank IC between the
    score and the forward return (yield change in pp for US10Y). Forward windows may not cross the end of the training period (embargo).
  * Splits: (A) tune 2018-01..2023-12, test 2024-01..latest, never touched during tuning. (B) expanding walk-forward, yearly refits,
    out-of-sample years 2021..2026, each year fitted only on earlier data (with embargo).
  * Adoption rule: a tuned set replaces the original only if BOTH (A) held-out and (B) walk-forward mean IC (avg of horizons)
    beat the original by >= 0.03 and the held-out IC is > 0. Otherwise the simpler original weights stay.
  * Signs are NOT tuned (weights >= 0 keep each component's economic meaning); sign consistency is reported as a diagnostic.
Outputs research/tuning_results.json (aggregates only: weights, IC, hit rates, bucket means; no prices or price series)."""
from __future__ import annotations
import itertools, json, datetime as dt
from pathlib import Path
import numpy as np
import pandas as pd
from scoring import assets as A
from scoring.engine import Engine, Missing

HZ = (5, 20, 60)
TRAIN_END = pd.Timestamp("2023-12-31")
WF_YEARS = list(range(2021, 2027))
STEP = 0.05
ADOPT_MIN_GAIN = 0.03
RETAIL_RESERVE = 0.10
OUT = Path(__file__).with_name("tuning_results.json")

GROUPS = {   # name -> (assets, original weight dict)
    "fx": (A.FX, A.W_FX), "gold": (["XAUUSD"], A.W_METAL), "metals": (["XAUUSD", "XAGUSD"], A.W_METAL),
    "energy": (["WTI"], A.W_OIL_V1), "indices": (["SPX", "NDX", "DJI"], A.W_INDEX_V1), "rates": (["US10Y"], A.W_YIELD),
}


# ------------------------------------------------------------------ data
V1 = {**{n: A.W_FX for n in A.FX}, "XAUUSD": A.W_METAL, "XAGUSD": A.W_METAL, "WTI": A.W_OIL_V1, "SPX": A.W_INDEX_V1, "NDX": A.W_INDEX_V1,
      "DJI": A.W_INDEX_V1, "US10Y": A.W_YIELD}


class AssetData:
    def __init__(self, name, eng, res):
        r = res[name]
        self.name, self.cls = name, r["cls"]
        self.v1 = V1[name]                                                     # baseline (v1.0) nominal weights
        self.comps = [c for c in self.v1 if c != "retail"]
        sc = r["scores"].reindex(columns=self.comps)
        self.S = sc.to_numpy(float)
        self.M = sc.notna().to_numpy(float)
        F = pd.DataFrame(1.0, index=sc.index, columns=self.comps)           # per-day weight factor (macro coverage), 1 if none
        for c in self.comps:
            cc = r["comps"].get(c)
            if cc is not None and not isinstance(cc, Missing) and cc.weight_factor is not None:
                F[c] = cc.weight_factor.reindex(sc.index)
        self.F = np.nan_to_num(F.to_numpy(float), nan=1.0)
        self.S0 = np.nan_to_num(self.S)
        self.idx = sc.index
        if name in A.FX:
            px = eng.fx_price(name).s
        else:
            px = eng.prices[A.OTHER[name][2].replace("price_", "")].s
        px = px.reindex(self.idx).ffill(limit=3)
        self.is_yield = self.cls == "yield"
        self.R = {}
        for h in HZ:
            self.R[h] = (px.shift(-h) - px) if self.is_yield else (px.shift(-h) / px - 1) * 100
            self.R[h] = self.R[h].to_numpy(float)
        w1 = np.array([self.v1[c] for c in self.comps])                       # validity/coverage as defined under v1.0 weights
        tot = self.totals(w1[None, :])[:, 0]
        cov = ((self.M * self.F) @ w1) / sum(self.v1.values())
        self.valid = ~np.isnan(tot) & (cov >= 0.60)

    def totals(self, Wc):
        """Wc: (N, K) weight matrix over self.comps -> (T, N) totals (NaN where nothing available)."""
        a = (self.S0 * self.F) @ Wc.T
        d = (self.M * self.F) @ Wc.T
        with np.errstate(invalid="ignore", divide="ignore"):
            t = np.where(d > 1e-12, a / d, np.nan)
        return t


def rank_cols(x):
    o = np.argsort(x, axis=0, kind="stable")
    r = np.empty_like(o, dtype=float)
    np.put_along_axis(r, o, np.arange(x.shape[0], dtype=float)[:, None].repeat(x.shape[1], 1), axis=0)
    return r


def row_mask(ad, lo, hi, h):
    """rows whose date in [lo, hi], fwd return available, and fwd window ends inside the period (embargo)."""
    pos = np.arange(len(ad.idx))
    inp = (ad.idx >= lo) & (ad.idx <= hi)
    last = np.where(inp)[0].max() if inp.any() else -1
    return inp & (pos + h <= last) & ad.valid & ~np.isnan(ad.R[h])


def ic_many(ad, Wc, lo, hi, T=None):
    """-> (N, len(HZ)) rank IC for each candidate weight vector and horizon."""
    T = ad.totals(Wc) if T is None else T
    out = np.full((Wc.shape[0], len(HZ)), np.nan)
    for j, h in enumerate(HZ):
        m = row_mask(ad, lo, hi, h)
        if m.sum() < 60:
            continue
        t = np.nan_to_num(T[m], nan=0.0)
        rt = rank_cols(t); rt = (rt - rt.mean(0)) / (rt.std(0) + 1e-12)
        rr = pd.Series(ad.R[h][m]).rank().to_numpy(); rr = (rr - rr.mean()) / (rr.std() + 1e-12)
        out[:, j] = (rt * rr[:, None]).mean(0)
    return out


def simplex(k, total, step=STEP):
    """all non-negative vectors with k entries on a `step` grid summing to `total`."""
    n = int(round(total / step))
    rows = []
    for c in itertools.product(range(n + 1), repeat=k - 1):
        if sum(c) <= n:
            rows.append(c + (n - sum(c),))
    return np.array(rows, dtype=float) * step


def free_weights(orig, comps):
    ws = np.array([orig[c] for c in comps])
    return ws


def group_objective(ads, Wc, lo, hi):
    ics = np.mean([ic_many(a, Wc, lo, hi) for a in ads], axis=0)        # (N, H) mean over assets
    return ics


# ------------------------------------------------------------------ evaluation of a fixed weight vector
def totals_for(ad, w):
    return ad.totals(np.asarray(w, float)[None, :])[:, 0]


def metrics(ad_total_pairs, lo, hi, thr=2.0):
    """ad_total_pairs: list of (AssetData, total array). -> dict of aggregated metrics over [lo, hi]."""
    ic = {h: [] for h in HZ}; hit = {h: [0, 0] for h in HZ}; up = {h: [0, 0] for h in HZ}
    bull = {h: [] for h in HZ}; bear = {h: [] for h in HZ}; neu = {h: [] for h in HZ}
    turn, flips, years = [], [], []
    se = {h: [] for h in HZ}
    pooled_s, pooled_r = [], []
    for ad, tot in ad_total_pairs:
        tot = np.where(ad.valid, tot, np.nan)
        for h in HZ:
            m = row_mask(ad, lo, hi, h) & ~np.isnan(tot)
            if m.sum() < 60:
                continue
            s, r = pd.Series(tot[m]), pd.Series(ad.R[h][m])
            ic[h].append(s.rank().corr(r.rank())); se[h].append(1 / np.sqrt(max(10, m.sum() / h)))
            a = np.abs(s.to_numpy()) >= thr
            rr = r.to_numpy()
            nz = a & (rr != 0)
            hit[h][0] += int((np.sign(s.to_numpy()[nz]) == np.sign(rr[nz])).sum()); hit[h][1] += int(nz.sum())
            up[h][0] += int((rr > 0).sum()); up[h][1] += int(len(rr))
            if not ad.is_yield:
                sv = s.to_numpy()
                bull[h] += list(rr[sv >= thr]); bear[h] += list(rr[sv <= -thr]); neu[h] += list(rr[np.abs(sv) < thr])
            if h == 20:
                pooled_s += list(s.to_numpy()); pooled_r += list(rr)
        inp = (ad.idx >= lo) & (ad.idx <= hi) & ~np.isnan(tot)
        t = tot[inp]
        if len(t) > 30:
            turn.append(np.nanmean(np.abs(np.diff(t))))
            b = np.where(t >= thr, 1, np.where(t <= -thr, -1, 0))
            flips.append((np.diff(b) != 0).sum() / (len(t) / 252.0))
    def mean(x): return float(np.nanmean(x)) if len(x) else None
    mm = lambda v: (float(np.mean(v)) if len(v) else None)
    out = {"ic": {str(h): mean(ic[h]) for h in HZ}, "ic_se": {str(h): mean(se[h]) for h in HZ},
           "hit_rate": {str(h): (hit[h][0] / hit[h][1] if hit[h][1] else None) for h in HZ},
           "hit_n": {str(h): hit[h][1] for h in HZ}, "base_up_share": {str(h): (up[h][0] / up[h][1] if up[h][1] else None) for h in HZ},
           "bull_ret": {str(h): mm(bull[h]) for h in HZ}, "bear_ret": {str(h): mm(bear[h]) for h in HZ}, "neutral_ret": {str(h): mm(neu[h]) for h in HZ},
           "n_bull": {str(h): len(bull[h]) for h in HZ}, "n_bear": {str(h): len(bear[h]) for h in HZ},
           "turnover_abs_change_per_day": mean(turn), "bias_flips_per_year": mean(flips)}
    out["ic_mean"] = float(np.nanmean([out["ic"][str(h)] for h in HZ if out["ic"][str(h)] is not None])) if any(v is not None for v in out["ic"].values()) else None
    if len(pooled_s) > 100:
        out["pooled_rank_corr_20d"] = float(pd.Series(pooled_s).rank().corr(pd.Series(pooled_r).rank()))
    return out


def comp_ic(ads, lo, hi):
    """single-component diagnostic: rank IC (mean over assets and horizons) of each component's own score."""
    comps = ads[0].comps; res = {}
    for k, c in enumerate(comps):
        vals = []
        for a in ads:
            if c not in a.comps: continue
            j = a.comps.index(c); w = np.zeros((1, len(a.comps))); w[0, j] = 1
            vals.append(ic_many(a, w, lo, hi)[0])
        res[c] = [float(np.nanmean(np.array(vals)[:, i])) if vals else None for i in range(len(HZ))]
    return res


# ------------------------------------------------------------------ main
def run():
    eng = Engine(); res = eng.run_all()
    data = {n: AssetData(n, eng, res) for n in A.FX + list(A.OTHER)}
    end = data["XAUUSD"].idx.max()
    out = {"generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "history": [str(data["XAUUSD"].idx.min().date()), str(end.date())],
           "train": ["2018-01-01", str(TRAIN_END.date())], "test": ["2024-01-01", str(end.date())], "horizons": list(HZ),
           "walk_forward_years": WF_YEARS, "step": STEP, "adopt_min_gain": ADOPT_MIN_GAIN, "groups": {}}
    t0 = pd.Timestamp("2018-01-01"); te0 = pd.Timestamp("2024-01-01")
    for g, (names, orig) in GROUPS.items():
        ads = [data[n] for n in names]; comps = ads[0].comps
        orig_w = np.array([orig[c] for c in comps]); free = 1.0 - (RETAIL_RESERVE if "retail" in orig else 0.0)
        # original weights are used as-is (they sum to free + retail) -> compare on the same scale: only ratios matter
        grid = simplex(len(comps), free)
        # --- (A) fixed split
        tr = group_objective(ads, grid, t0, TRAIN_END)
        te = group_objective(ads, grid, te0, end)
        score_tr = np.nanmean(tr, axis=1)
        best = int(np.nanargmax(score_tr))
        w_tuned = grid[best]
        w_orig_free = orig_w / orig_w.sum() * free
        eq = np.full(len(comps), free / len(comps))
        # candidate-landscape diagnostics (does in-sample rank predict out-of-sample rank?)
        score_te = np.nanmean(te, axis=1)
        ok = ~np.isnan(score_tr) & ~np.isnan(score_te)
        rank_corr_tr_te = float(pd.Series(score_tr[ok]).rank().corr(pd.Series(score_te[ok]).rank()))
        orig_te_idx = int(np.argmin(np.abs(grid - w_orig_free).sum(1)))
        pct = lambda arr, v: float(100 * np.mean(arr[ok] <= v))
        sets = {"original": w_orig_free, "tuned": w_tuned, "equal": eq}
        ev = {}
        for nm, w in sets.items():
            pairs = [(a, totals_for(a, w)) for a in ads]
            ev[nm] = {"train": metrics(pairs, t0, TRAIN_END), "test": metrics(pairs, te0, end), "full": metrics(pairs, t0, end)}
        # --- (B) walk-forward
        wf_weights = {}
        wf_tot = {a.name: np.full(len(a.idx), np.nan) for a in ads}
        for y in WF_YEARS:
            lo_y, hi_y = pd.Timestamp(f"{y}-01-01"), min(pd.Timestamp(f"{y}-12-31"), end)
            if lo_y > end: continue
            fit = np.nanmean(group_objective(ads, grid, t0, lo_y - pd.Timedelta(days=1)), axis=1)
            wy = grid[int(np.nanargmax(fit))]; wf_weights[str(y)] = dict(zip(comps, [round(float(x), 2) for x in wy]))
            for a in ads:
                tt = totals_for(a, wy); m = (a.idx >= lo_y) & (a.idx <= hi_y); wf_tot[a.name][m] = tt[m]
        wf_lo = pd.Timestamp(f"{WF_YEARS[0]}-01-01")
        wf_pairs = [(a, wf_tot[a.name]) for a in ads]
        wf_orig = [(a, totals_for(a, w_orig_free)) for a in ads]
        wf = {"tuned_walk_forward": metrics(wf_pairs, wf_lo, end), "original_same_period": metrics(wf_orig, wf_lo, end)}
        # --- adoption rule
        gA = ev["tuned"]["test"]["ic_mean"] - ev["original"]["test"]["ic_mean"]
        gB = wf["tuned_walk_forward"]["ic_mean"] - wf["original_same_period"]["ic_mean"]
        adopt = bool(gA >= ADOPT_MIN_GAIN and gB >= ADOPT_MIN_GAIN and ev["tuned"]["test"]["ic_mean"] > 0)
        out["groups"][g] = {
            "assets": names, "components": comps, "grid_size": int(len(grid)),
            "weights": {"original": dict(zip(comps, [round(float(x), 3) for x in w_orig_free])), "tuned": dict(zip(comps, [round(float(x), 3) for x in w_tuned])),
                        "equal": dict(zip(comps, [round(float(x), 3) for x in eq])), "retail_reserved": RETAIL_RESERVE if "retail" in orig else 0.0},
            "eval": ev, "walk_forward": wf, "walk_forward_weights": wf_weights,
            "single_component_ic": {"train": comp_ic(ads, t0, TRAIN_END), "test": comp_ic(ads, te0, end)},
            "landscape": {"train_vs_test_rank_corr_across_grid": rank_corr_tr_te,
                          "test_ic_percentile_of_original": pct(score_te, score_te[orig_te_idx]),
                          "test_ic_percentile_of_tuned": pct(score_te, score_te[best]),
                          "test_ic_best_possible_in_hindsight": float(np.nanmax(score_te)), "test_ic_median_of_grid": float(np.nanmedian(score_te))},
            "gain_heldout": gA, "gain_walk_forward": gB, "adopt_tuned": adopt}
        print(f"[{g}] orig test IC {ev['original']['test']['ic_mean']:+.3f} tuned test IC {ev['tuned']['test']['ic_mean']:+.3f} | WF orig {wf['original_same_period']['ic_mean']:+.3f} WF tuned {wf['tuned_walk_forward']['ic_mean']:+.3f} | train orig {ev['original']['train']['ic_mean']:+.3f} tuned {ev['tuned']['train']['ic_mean']:+.3f} | adopt={adopt}")
    # ---- overall (all 28 markets): original v1.0 weights vs the shipped set (tuned where the adoption rule passed, else original)
    def wfor(g, which):
        return np.array([out["groups"][g]["weights"][which][c] for c in out["groups"][g]["components"]])
    def pick(g):
        return "tuned" if out["groups"][g]["adopt_tuned"] else "original"
    asset_group = {**{n: "fx" for n in A.FX}, "XAUUSD": "metals", "XAGUSD": "metals", "WTI": "energy", "SPX": "indices", "NDX": "indices", "DJI": "indices", "US10Y": "rates"}
    shipped_choice = {"fx": pick("fx"), "gold": pick("gold"), "metals": pick("metals"), "energy": pick("energy"), "indices": pick("indices"), "rates": pick("rates")}
    # gold is tuned as its own set only if it is adopted on its own; silver follows the metals set
    ov = {}
    for nm in ("original", "shipped"):
        pairs = []
        for n, ad in data.items():
            g = asset_group[n]
            if n == "XAUUSD" and nm == "shipped":
                w = wfor("gold", shipped_choice["gold"])
            else:
                w = wfor(g, "original" if nm == "original" else shipped_choice[g])
            pairs.append((ad, totals_for(ad, w)))
        ov[nm] = {"train": metrics(pairs, t0, TRAIN_END), "test": metrics(pairs, te0, end), "full": metrics(pairs, t0, end)}
    out["overall"] = ov
    out["shipped_choice"] = shipped_choice
    # ---- current gold score under each set (latest row)
    gd = data["XAUUSD"]; last = len(gd.idx) - 1
    cur = {}
    for nm in ("original", "tuned"):
        w = wfor("gold", nm); cur[nm] = float(totals_for(gd, w)[last]); 
    cur["as_of"] = str(gd.idx[last].date()); cur["components"] = {c: (None if np.isnan(gd.S[last, i]) else round(float(gd.S[last, i]), 2)) for i, c in enumerate(gd.comps)}
    out["gold_current"] = cur
    OUT.write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    run()
