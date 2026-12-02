"""Publishing-policy guard: what is in site/data/ is what the public site may show."""
import json, re, unittest
from pathlib import Path

SD = Path(__file__).resolve().parent.parent / "site" / "data"
ROOT = SD.parent.parent


def walk(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from walk(v, f"{path}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o[:3]):
            yield from walk(v, f"{path}[]")
    else:
        yield path, o


class TuningConsistency(unittest.TestCase):
    def test_adoption_rule_and_shipped_weights(self):
        import scoring.assets as A
        r = json.loads((ROOT / "research" / "tuning_results.json").read_text())
        for k, g in r["groups"].items():
            ok = (g["gain_heldout"] >= r["adopt_min_gain"] and g["gain_walk_forward"] >= r["adopt_min_gain"]
                  and g["eval"]["tuned"]["test"]["ic_mean"] > 0)
            self.assertEqual(bool(g["adopt_tuned"]), ok, k)
        for k, w in (("energy", A.W_OIL), ("indices", A.W_INDEX)):
            g = r["groups"][k]
            exp = g["weights"]["tuned" if r["shipped_choice"][k] == "tuned" else "original"]
            for c, v in exp.items():
                self.assertAlmostEqual(w[c], v, places=6, msg=(k, c))
            self.assertAlmostEqual(sum(w.values()), 1.0, places=6)
        self.assertEqual(r["shipped_choice"]["gold"], "original")


class SiteDataPolicy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = {p.stem: json.loads(p.read_text()) for p in SD.glob("*.json")}

    def test_expected_files(self):
        for n in ("scores", "score_history", "cot", "macro", "sentiment", "sources", "manifest", "meta"):
            self.assertIn(n, self.files)

    def test_no_aaii_values_or_restricted(self):
        blob = {k: json.dumps(v) for k, v in self.files.items() if k not in ("sources", "manifest")}
        for k, s in blob.items():
            self.assertNotIn("aaii_score", s, k)
            self.assertNotIn("bull_bear", s.lower(), k)
            self.assertNotIn("restricted", s, k)

    def test_no_raw_yahoo_prices(self):
        s = json.dumps(self.files["scores"])
        for bad in ('"close"', '"sma50"', '"sma200"', '"underlying_price"'):
            self.assertNotIn(bad, s)
        self.assertNotIn("underlying_price", json.dumps(self.files["sentiment"]))
        for t in ("GLD", "SPY", "QQQ", "SLV", "USO", "IWM", "DIA"):  # only top-5 walls per side, no full chain
            w = self.files["sentiment"]["walls"][t]
            for scope in ("nearest", "all_expiries"):
                self.assertLessEqual(len(w[scope]["call_walls"]), 5)
                self.assertLessEqual(len(w[scope]["put_walls"]), 5)
            self.assertIn("snapshot_date", w)

    def test_cboe_derived_only(self):
        for k, p in self.files["sentiment"]["putcall"].items():
            self.assertEqual(set(p["pct_hist"]), {"d", "v"})
            self.assertTrue(all(0 <= x <= 100 for x in p["pct_hist"]["v"] if x is not None))
            self.assertNotIn("values", p)

    def test_ice_credit_no_history(self):
        for c in self.files["macro"]["credit"].values():
            self.assertNotIn("d", c)
            self.assertFalse(c["history_published"])

    def test_every_series_has_source_and_asof(self):
        def metas(o):
            if isinstance(o, dict):
                if "source_url" in o and "series_id" in o:
                    yield o
                for v in o.values():
                    yield from metas(v)
            elif isinstance(o, list):
                for v in o:
                    yield from metas(v)
        n = 0
        for name in ("cot", "macro", "sentiment"):
            for m in metas(self.files[name]):
                n += 1
                self.assertTrue(m["source_url"].startswith("http"), m["series_id"])
                self.assertTrue(m["fetched_at"].endswith("Z"), m["series_id"])
                self.assertIsNotNone(m["source_asof"], m["series_id"])
        self.assertGreater(n, 40)

    def test_scores_carry_sources_and_disclaimer(self):
        sc = self.files["scores"]
        self.assertIn("not investment advice", sc["disclaimer"].lower())
        for k, a in sc["assets"].items():
            self.assertIn("display", a)
            for c in a["components"].values():
                self.assertTrue(c["sources"], k)
                self.assertRegex(c["as_of"], r"^\d{4}-\d\d-\d\d$")

    def test_missing_macro_marked_not_filled(self):
        h = self.files["macro"]["heat"]
        # Japan CPI: the free OECD series ends in 2021 -> must be shown as missing, never filled
        self.assertEqual(h["JP"]["inflation"]["status"], "missing")
        self.assertIn("stale", h["JP"]["inflation"]["reason"])
        self.assertNotIn("v", h["JP"]["inflation"])
        for c, cell in h.items():           # every non-missing cell carries a source + as-of
            for k in ("jobs", "inflation", "growth"):
                if cell[k]["status"] != "missing":
                    self.assertTrue(cell[k]["src"] and cell[k]["asof"], (c, k))

    def test_calendar_is_a_short_window_and_labelled(self):
        import datetime as dt
        c = self.files.get("calendar")
        self.assertIsNotNone(c)
        self.assertIn("Forecasts are unverified", c["forecast_notice"])
        self.assertIn("biquote", c["meta"]["credit"])
        self.assertTrue(c["meta"]["source_url"].startswith("https://"))
        if c["events"]:
            a = dt.datetime.fromisoformat(c["window_from"].replace("Z", "+00:00"))
            b = dt.datetime.fromisoformat(c["window_to"].replace("Z", "+00:00"))
            self.assertLessEqual((b - a).days, 14)                  # terms: no archive / bulk feed, only the rolling two weeks
            for e in c["events"]:
                self.assertTrue(a.isoformat().replace("+00:00", "Z") <= e["time"] <= b.isoformat().replace("+00:00", "Z"))
                self.assertNotIn("id", e)
            self.assertEqual({e["currency"] for e in c["events"]} - set(c["currencies"]), set())

    def test_evidence_has_no_prices_and_economy_is_sourced(self):
        b = self.files.get("backtest", {})
        if b.get("buckets"):
            blob = json.dumps(b)
            for bad in ('"close"', '"px"', '"price"', '"d":'):
                self.assertNotIn(bad, blob)          # aggregates only: no dated series, no price levels
            self.assertIn("in-sample", b["kind"])
        t = self.files.get("tuning")
        self.assertIsNotNone(t)
        blob = json.dumps(t)
        for bad in ('"close"', '"px"', '"price"', '"d":', '"dates"'):
            self.assertNotIn(bad, blob)
        for k, sr in self.files.get("economy", {}).get("series", {}).items():
            self.assertTrue(sr["meta"]["source_url"].startswith("https://"), k)
            self.assertRegex(sr["latest_date"], r"^\d{4}-\d\d-\d\d$")

    def test_valid_json_numbers(self):
        for k, v in self.files.items():
            for p, x in walk(v):
                if isinstance(x, float):
                    self.assertTrue(x == x and abs(x) != float("inf"), (k, p))


if __name__ == "__main__":
    unittest.main()
