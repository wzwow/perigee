import json, tempfile, unittest, sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scoring import util, inputs, components as C
from scoring.engine import Engine, Missing
from scoring.run import top_setups

HAVE_DATA = (inputs.DATA / "scores.json").exists() and (inputs.DATA / "cot" / "cot_GOLD.json").exists()


class TestUtil(unittest.TestCase):
    def test_rolling_pct(self):
        s = pd.Series([1, 2, 3, 4, 5.0])
        p = util.rolling_pct(s, 5, 5)
        self.assertEqual(p.iloc[-1], 100.0)
        self.assertTrue(np.isnan(p.iloc[0]))
        p2 = util.rolling_pct(pd.Series([5, 4, 3, 2, 1.0]), 5, 5)
        self.assertEqual(p2.iloc[-1], 20.0)

    def test_bias_labels_and_coverage_gate(self):
        self.assertEqual(util.bias_label(6, 1.0), "Strong Bullish")
        self.assertEqual(util.bias_label(2.0, 1.0), "Bullish")
        self.assertEqual(util.bias_label(1.99, 1.0), "Neutral")
        self.assertEqual(util.bias_label(-2.0, 1.0), "Bearish")
        self.assertEqual(util.bias_label(-5.0, 1.0), "Strong Bearish")
        self.assertEqual(util.bias_label(8, 0.5), "Insufficient data")
        self.assertEqual(util.bias_label(float("nan"), 1.0), "Insufficient data")

    def test_asof_no_lookahead_and_staleness(self):
        obs = pd.DataFrame({"known": pd.to_datetime(["2020-01-10"]), "obs": pd.to_datetime(["2020-01-07"]), "v": [1.0]})
        cal = pd.bdate_range("2020-01-06", "2020-01-20")
        m = util.asof_daily(obs, cal, max_age_days=5)
        self.assertTrue(m.loc["2020-01-09", "v"] != m.loc["2020-01-09", "v"])   # NaN before it was known
        self.assertEqual(m.loc["2020-01-10", "v"], 1.0)
        self.assertEqual(m.loc["2020-01-10"]["obs"], pd.Timestamp("2020-01-07"))
        self.assertEqual(m.loc["2020-01-10", "v"], 1.0)                        # age 3 <= 5
        self.assertTrue(pd.isna(m.loc["2020-01-13", "v"]))                     # age 6 > 5 -> stale: dropped, never carried
        self.assertTrue(pd.isna(m.loc["2020-01-15", "v"]))


class TestTrend(unittest.TestCase):
    def test_monotone_series(self):
        up = pd.Series(100 * np.exp(np.linspace(0, 1, 400)), index=pd.bdate_range("2020-01-01", periods=400))
        t = C.trend_series(up).dropna(subset=["score"])
        self.assertGreater(t["score"].iloc[-1], 8)
        down = pd.Series(100 * np.exp(-np.linspace(0, 1, 400)), index=up.index)
        self.assertLess(C.trend_series(down)["score"].dropna().iloc[-1], -8)

    def test_needs_history(self):
        short = pd.Series(np.linspace(100, 110, 100), index=pd.bdate_range("2020-01-01", periods=100))
        self.assertTrue(C.trend_series(short)["score"].isna().all())   # <252 bars: no score, nothing invented

    def test_scale_bounds(self):
        rng = np.random.default_rng(0)
        s = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.01, 800))), index=pd.bdate_range("2019-01-01", periods=800))
        sc = C.trend_series(s)["score"].dropna()
        self.assertTrue(sc.between(-10, 10).all())


class TestCOTLagSynthetic(unittest.TestCase):
    def test_release_lag(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "cot").mkdir()
        dates = pd.date_range("2015-01-06", periods=300, freq="7D")        # Tuesdays
        vals = [{"date": d.strftime("%Y-%m-%d"), "net_noncomm_pct_oi": float(i % 50)} for i, d in enumerate(dates)]
        (tmp / "cot" / "cot_TEST.json").write_text(json.dumps({"series_id": "cot_TEST", "values": vals, "status": "ok"}))
        old = inputs.DATA
        inputs.DATA = tmp
        try:
            cal = pd.bdate_range("2019-01-01", "2020-12-31")
            c = C.cot_component("TEST", cal)
            i = 200
            rep = dates[i]                                      # a Tuesday report date
            before = pd.Timestamp(rep) + pd.Timedelta(days=3)   # Friday release day: NOT yet usable (conservative +4d)
            after = pd.Timestamp(rep) + pd.Timedelta(days=6)    # following Monday: usable
            if before in cal and after in cal:
                self.assertEqual(c.obs[before], dates[i - 1])
                self.assertEqual(c.obs[after], rep)
            inv = C.cot_component("TEST", cal, invert=True)
            self.assertAlmostEqual(float(inv.score.dropna().iloc[10]), -float(c.score.dropna().iloc[10]))
        finally:
            inputs.DATA = old


class TestAggregation(unittest.TestCase):
    def _eng(self):
        e = Engine.__new__(Engine)
        e.cal = pd.bdate_range("2024-01-01", periods=3)
        return e

    def _comp(self, v, cal, wf=None):
        s = pd.Series(v, index=cal)
        return C.Comp(s, pd.DataFrame(index=cal), pd.Series(cal, index=cal), [], "", wf)

    def test_missing_components_are_dropped_and_reweighted(self):
        e = self._eng()
        comps = {"a": self._comp([4.0, 4.0, 4.0], e.cal), "b": self._comp([-2.0, np.nan, -2.0], e.cal), "c": Missing("no data")}
        weights = {"a": 0.5, "b": 0.3, "c": 0.2}
        sc, eff, total, cov, agree = e.aggregate(comps, weights)
        self.assertAlmostEqual(total.iloc[0], (4 * 0.5 - 2 * 0.3) / 0.8)
        self.assertAlmostEqual(total.iloc[1], 4.0)                    # b stale that day -> only a counts
        self.assertAlmostEqual(cov.iloc[0], 0.8)
        self.assertAlmostEqual(cov.iloc[1], 0.5)
        self.assertAlmostEqual(agree.iloc[0], 0.5 / 0.8)

    def test_weight_factor_scales_partial_coverage(self):
        e = self._eng()
        wf = pd.Series([1 / 3] * 3, index=e.cal)
        comps = {"a": self._comp([6.0] * 3, e.cal), "m": self._comp([-6.0] * 3, e.cal, wf)}
        sc, eff, total, cov, _ = e.aggregate(comps, {"a": 0.5, "m": 0.5})
        self.assertAlmostEqual(total.iloc[0], (6 * 0.5 - 6 * 0.5 / 3) / (0.5 + 0.5 / 3))
        self.assertAlmostEqual(cov.iloc[0], (0.5 + 0.5 / 3) / 1.0)

    def test_top_setups_filters(self):
        a = {"X": {"total": 6.0, "coverage": 0.5, "agreement": 1, "bias": "x", "components": {}},
             "Y": {"total": 1.0, "coverage": 1.0, "agreement": 1, "bias": "x", "components": {}},
             "Z": {"total": -4.0, "coverage": 0.9, "agreement": 0.8, "bias": "Bearish", "components": {"cot": {"score": -4}}},
             "W": {"total": 3.0, "coverage": 0.9, "agreement": 1.0, "bias": "Bullish", "components": {"cot": {"score": 3}}}}
        r = top_setups(a)
        self.assertEqual([x["asset"] for x in r], ["Z", "W"] if 4 * 0.8 > 3 else ["W", "Z"])
        self.assertEqual(r[0]["rank"], 1)


@unittest.skipUnless(HAVE_DATA, "pipeline data not present")
class TestRealData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.full = Engine()
        cls.res = cls.full.run_all()

    def test_all_prices_loaded(self):
        self.assertFalse([k for k, v in self.full.prices.items() if isinstance(v, Missing)])

    def test_scores_in_range(self):
        for name, r in self.res.items():
            t = r["total"].dropna()
            self.assertTrue(t.between(-10, 10).all(), name)
            self.assertTrue(r["coverage"].between(0, 1).all(), name)

    def test_pair_cot_signs(self):
        jpy = self.full.cot("JPY").score
        usdjpy = self.res["USDJPY"]["comps"]["cot"].score
        eurusd = self.res["EURUSD"]["comps"]["cot"].score
        d = jpy.dropna().index[-1]
        self.assertAlmostEqual(usdjpy[d], -jpy[d])                     # USD base: inverse of JPY futures positioning
        self.assertAlmostEqual(eurusd[d], self.full.cot("EUR").score[d])

    def test_no_lookahead_truncation(self):
        """Score on D computed from the FULL dataset == score computed when everything not yet known on D is removed."""
        for ds in ("2020-03-20", "2024-06-14"):
            self._truncation_check(pd.Timestamp(ds))

    def _truncation_check(self, D):
        inputs.CUTOFF = D
        try:
            e = Engine(end=D)
            r = e.run_all()
            trunc = {k: v["total"].get(D) for k, v in r.items()}
        finally:
            inputs.CUTOFF = None
        for k, v in self.res.items():
            full = v["total"].get(D)
            if pd.isna(full) and pd.isna(trunc[k]):
                continue
            self.assertAlmostEqual(full, trunc[k], places=6, msg=k)

    def test_gold_has_priority_components(self):
        g = json.loads((inputs.DATA / "scores.json").read_text())["assets"]["XAUUSD"]
        self.assertTrue({"cot", "trend", "real_yield", "usd", "sentiment"} <= set(g["components"]))
        self.assertEqual([m["component"] for m in g["missing"]], ["retail"])


if __name__ == "__main__":
    unittest.main()
