import datetime as dt, unittest
from pipeline import econ_calendar as C
from sitegen.extras import gold_tag


class TestWindow(unittest.TestCase):
    def test_two_singapore_weeks_from_monday(self):
        a, b = C.window(dt.datetime(2026, 12, 2, 13, 30, tzinfo=dt.timezone.utc))   # Wed 21:30 SGT
        self.assertEqual(a, dt.datetime(2026, 11, 29, 16, 0, tzinfo=dt.timezone.utc))  # Mon 30 Nov 00:00 SGT
        self.assertEqual(b - a, dt.timedelta(days=14))

    def test_sunday_belongs_to_week_just_ending(self):
        a, _ = C.window(dt.datetime(2026, 12, 6, 10, 0, tzinfo=dt.timezone.utc))      # Sun 18:00 SGT
        self.assertEqual(a, dt.datetime(2026, 11, 29, 16, 0, tzinfo=dt.timezone.utc))


class TestGoldTag(unittest.TestCase):
    def t(self, name, cc="US"):
        return gold_tag({"countryCode": cc, "name": name})

    def test_us_events_that_move_gold(self):
        self.assertEqual(self.t("CPI m/m"), "CPI")
        self.assertEqual(self.t("Core PCE Price Index y/y"), "PCE")
        self.assertEqual(self.t("Nonfarm Payrolls"), "Jobs report (NFP)")
        self.assertEqual(self.t("Fed Interest Rate Decision"), "FOMC")
        self.assertEqual(self.t("FOMC Press Conference"), "FOMC")
        self.assertEqual(self.t("Fed Governor Bowman Speech"), "Fed speaker")
        self.assertEqual(self.t("GDP q/q"), "US GDP")

    def test_not_tagged(self):
        self.assertIsNone(self.t("CPI m/m", "GB"))             # non-US
        self.assertIsNone(self.t("ECB President Lagarde Speech", "EU"))
        self.assertIsNone(self.t("10-Year Note Auction"))
        self.assertIsNone(self.t("Michigan Inflation Expectations"))
        self.assertIsNone(self.t("ISM Manufacturing PMI"))


if __name__ == "__main__":
    unittest.main()
