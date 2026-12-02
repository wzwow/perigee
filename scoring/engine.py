"""Assemble components -> per-asset daily scores (history) and the current detailed snapshot."""
from __future__ import annotations
import numpy as np
import pandas as pd
from . import assets as A
from .components import *  # noqa
from .components import Comp, _neg
from .inputs import load_price
from .util import clip, bias_label, MIN_COVERAGE

HISTORY_START = "2018-01-01"


class Missing:
    def __init__(self, reason):
        self.reason = reason


class Engine:
    def __init__(self, end=None, start=HISTORY_START):
        self.prices = {}
        for name in ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD", "AUDUSD", "NZDUSD", "DXY", "GOLD_FUT", "SILVER_FUT",
                     "WTI_FUT", "SPX", "NDX", "DJI", "US10Y_YLD"]:
            try:
                self.prices[name] = load_price(f"prices/price_{name}.json")
            except Exception as e:  # noqa: BLE001
                self.prices[name] = Missing(f"{name} price unavailable: {e}")
        ends = [p.s.index.max() for p in self.prices.values() if not isinstance(p, Missing)]
        if ends:
            last = max(ends)
        else:  # every price source down (e.g. Yahoo blocked): score as of today's last weekday; trend/USD components drop out
            last = pd.Timestamp(pd.Timestamp.now("UTC").date())
            while last.weekday() > 4:
                last -= pd.Timedelta(days=1)
        self.end = pd.Timestamp(end) if end else last
        self.cal = pd.bdate_range(start, self.end)
        self._cot, self._macro, self._cache = {}, {}, {}

    # ---- shared pieces
    def cot(self, key, invert=False):
        k = (key, invert)
        if k not in self._cot:
            try:
                self._cot[k] = cot_component(key, self.cal, invert)
            except Exception as e:  # noqa: BLE001
                self._cot[k] = Missing(f"COT {key} unavailable: {e}")
        return self._cot[k]

    def shared(self, name, fn):
        if name not in self._cache:
            try:
                self._cache[name] = fn()
            except Exception as e:  # noqa: BLE001
                self._cache[name] = Missing(f"{name} unavailable: {e}")
        return self._cache[name]

    def price(self, name):
        return self.prices[name]

    def fx_price(self, pair):
        """Native USD pairs as fetched; crosses synthesised from USD pairs: (base in USD)/(quote in USD)."""
        b, q = pair[:3], pair[3:]
        if pair in A.MAJORS:
            return self.prices[pair]
        legs = []
        for c in (b, q):
            leg, inv = A.USD_LEG[c]
            p = self.prices[leg]
            if isinstance(p, Missing):
                return p
            legs.append((p, inv))
        df = pd.concat([(1.0 / p.s if inv else p.s) for p, inv in legs], axis=1, join="inner")
        s = df.iloc[:, 0] / df.iloc[:, 1]
        from .inputs import Series, Src
        src_list = [p.src for p, _ in legs]
        out = Series(s.dropna(), src_list[0], None, None)
        out.src_list = src_list
        return out

    # ---- component builders per asset
    def build(self, asset):
        if asset in A.FX:
            return self.build_fx(asset)
        cls, label, pfile, cotkey, inv, weights, mac = A.OTHER[asset]
        comps = {}
        p = self.prices[pfile.replace("price_", "")]
        comps["cot"] = self.cot(cotkey, inv)
        comps["trend"] = Missing(p.reason) if isinstance(p, Missing) else trend_component(p, self.cal)
        if cls == "metal":
            comps["real_yield"] = self.shared("real_yield", lambda: real_yield_component(self.cal))
            dxy = self.prices["DXY"]
            comps["usd"] = Missing(dxy.reason) if isinstance(dxy, Missing) else self.shared("usd", lambda: usd_component(self.cal, dxy))
            comps["sentiment"] = self.shared("gpr", lambda: gpr_component(self.cal))
            comps["retail"] = Missing("no free, terms-compliant retail positioning feed yet (Myfxbook/IG need the user's login)")
        elif cls == "oil":
            dxy = self.prices["DXY"]
            comps["usd"] = Missing(dxy.reason) if isinstance(dxy, Missing) else self.shared("usd", lambda: usd_component(self.cal, dxy))
            comps["sentiment"] = self.shared("vix", lambda: vix_component(self.cal))
            comps["macro"] = self.shared("macro_US", lambda: macro_single("USD", self.cal)) or Missing("no US macro")
        elif cls == "index":
            parts = {}
            for k, fn in (("put_call", pc_component), ("vix", vix_component), ("aaii", aaii_component)):
                c = self.shared(k, lambda fn=fn: fn(self.cal))
                if not isinstance(c, Missing):
                    parts[k] = c
            comps["sentiment"] = mean_comp(parts, "mean of available: equity put/call (contrarian), VIX momentum, AAII spread (contrarian)") if parts else Missing("no sentiment inputs")
            comps["macro"] = self.shared("macro_US", lambda: macro_single("USD", self.cal)) or Missing("no US macro")
        elif cls == "yield":
            comps["macro"] = self.shared("macro_US", lambda: macro_single("USD", self.cal)) or Missing("no US macro")
        return comps, weights, cls, label

    def build_fx(self, pair):
        b, q = pair[:3], pair[3:]
        comps = {}
        cb = Comp(pd.Series(0.0, index=self.cal), pd.DataFrame(index=self.cal), pd.Series(self.cal, index=self.cal), [], "USD baseline") if b == "USD" else self.cot(A.COT_KEY[b])
        cq = Comp(pd.Series(0.0, index=self.cal), pd.DataFrame(index=self.cal), pd.Series(self.cal, index=self.cal), [], "USD baseline") if q == "USD" else self.cot(A.COT_KEY[q])
        if isinstance(cb, Missing) or isinstance(cq, Missing):
            comps["cot"] = Missing((cb if isinstance(cb, Missing) else cq).reason)
        else:
            inp = pd.concat([cb.inputs.add_suffix(f"_{b}"), cq.inputs.add_suffix(f"_{q}")], axis=1)
            comps["cot"] = Comp(clip(cb.score - cq.score), inp, pd.concat([cb.obs, cq.obs], axis=1).min(axis=1), cb.srcs + cq.srcs,
                                f"COT score({b}) - COT score({q}); USD side = 0 because currency futures are quoted vs USD")
        p = self.fx_price(pair)
        if isinstance(p, Missing):
            comps["trend"] = Missing(p.reason)
        else:
            srcs = getattr(p, "src_list", [p.src])
            comps["trend"] = trend_from_series(p.s, srcs, self.cal, "synthetic cross from USD pairs" if pair in A.MINORS else "")
        try:
            comps["rates"] = rates_pair(b, q, self.cal)
        except Exception as e:  # noqa: BLE001
            comps["rates"] = Missing(f"policy rates unavailable: {e}")
        mp = macro_pair(b, q, self.cal)
        if mp is None:
            lack = [c for c in (b, q) if c != "USD" and c not in MACRO_SPECS]
            comps["macro"] = Missing(f"no free macro series for {'/'.join(lack)} (see SCORING.md gaps)")
        else:
            comps["macro"] = mp
        comps["retail"] = Missing("no free, terms-compliant retail positioning feed yet (Myfxbook/IG need the user's login)")
        return comps, A.W_FX, "fx", f"{b}/{q}"

    # ---- aggregation
    def aggregate(self, comps, weights):
        idx = self.cal
        sc = pd.DataFrame(index=idx)
        eff = pd.DataFrame(index=idx)
        for name, w in weights.items():
            c = comps.get(name)
            if c is None or isinstance(c, Missing):
                sc[name] = np.nan
                eff[name] = np.nan
                continue
            sc[name] = c.score.reindex(idx)
            f = c.weight_factor.reindex(idx) if c.weight_factor is not None else 1.0
            eff[name] = w * f
            eff.loc[sc[name].isna(), name] = np.nan
        wsum = eff.sum(axis=1, min_count=1)
        total = (sc * eff).sum(axis=1, min_count=1) / wsum
        coverage = eff.sum(axis=1) / sum(weights.values())
        # agreement: share of available weight whose sign agrees with the total
        agree = ((np.sign(sc).mul(np.sign(total), axis=0) > 0) * eff).sum(axis=1) / wsum
        return sc, eff, total, coverage, agree

    def run_all(self):
        out = {}
        for asset in A.FX + list(A.OTHER):
            comps, weights, cls, label = self.build(asset)
            sc, eff, total, cov, agree = self.aggregate(comps, weights)
            out[asset] = dict(comps=comps, weights=weights, cls=cls, label=label, scores=sc, eff=eff, total=total, coverage=cov, agreement=agree)
        return out
