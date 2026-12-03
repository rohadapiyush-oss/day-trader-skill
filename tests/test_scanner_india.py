import datetime
import io
import json
import os
import unittest
from contextlib import redirect_stdout, redirect_stderr

from _load import load, FIX

scan = load("trader-scanner-india", "scan")

SDIR = os.path.join(FIX, "trader-scanner-india")
DT = datetime.datetime
D = datetime.date


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = scan.main(argv)
    return code, out.getvalue(), err.getvalue()


class Universe(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(SDIR, "EQUITY_L.csv"), encoding="utf-8") as fh:
            self.equity_text = fh.read()
        with open(os.path.join(SDIR, "ind_nifty50list.csv"), encoding="utf-8") as fh:
            self.n50 = fh.read()
        with open(os.path.join(SDIR, "ind_nifty500list.csv"), encoding="utf-8") as fh:
            self.n500 = fh.read()

    def test_eq_series_kept_be_and_bz_dropped(self):
        kept, counts, _ = scan.build_universe(self.equity_text, {})
        self.assertEqual([s for s, _ in kept], ["INFY", "M&M", "RELIANCE", "SMALLCAP", "TCS"])
        self.assertEqual(counts["rows"], 7)
        self.assertEqual(counts["BE"], 1)
        self.assertEqual(counts["BZ"], 1)
        self.assertEqual(dict(kept)["RELIANCE"], "Reliance Industries Limited")

    def test_nifty50_membership(self):
        kept, _, idx = scan.build_universe(self.equity_text, {"nifty50": self.n50})
        self.assertEqual(idx["nifty50"], {"RELIANCE", "TCS", "INFY", "M&M"})
        self.assertNotIn("SMALLCAP", idx["nifty50"])  # on the 500 list, not the 50

    def test_nifty500_membership(self):
        kept, _, idx = scan.build_universe(self.equity_text, {"nifty500": self.n500})
        self.assertIn("SMALLCAP", idx["nifty500"])

    def test_cli_universe_offline_index_nifty50(self):
        out_path = os.path.join(SDIR, "_universe_test_out.txt")
        try:
            code, out, err = run(["universe", "--offline", SDIR, "--index", "nifty50", "--out", out_path])
            self.assertEqual(code, 0)
            with open(out_path, encoding="utf-8") as fh:
                lines = [ln.split("|")[0] for ln in fh.read().splitlines()]
            self.assertEqual(sorted(lines), ["INFY", "M&M", "RELIANCE", "TCS"])
            self.assertIn("NIFTY 50", out)
        finally:
            if os.path.exists(out_path):
                os.remove(out_path)


class AmpersandSymbol(unittest.TestCase):
    """A real NIFTY 50 name, M&M, must not corrupt the Yahoo query string."""

    def test_spark_path_encodes_ampersand(self):
        path = scan.spark_path(["M&M", "TCS"], "1d", "5m", "nse")
        self.assertNotIn("M&M.NS,TCS.NS", path)  # a bare & would start a new query param
        self.assertIn("M%26M.NS", path)

    def test_chart_path_encodes_ampersand(self):
        path = scan.chart_path("M&M", "1d", "5m", "nse")
        self.assertIn("M%26M.NS", path)

    def test_to_yahoo_and_back(self):
        self.assertEqual(scan.to_yahoo("m&m", "nse"), "M&M.NS")
        self.assertEqual(scan.to_yahoo("reliance", "bse"), "RELIANCE.BO")
        self.assertEqual(scan.from_yahoo("M&M.NS"), "M&M")
        self.assertEqual(scan.from_yahoo("RELIANCE.BO"), "RELIANCE")


class Time(unittest.TestCase):
    def test_ist_offset_is_fixed_five_thirty_no_dst(self):
        winter = scan.to_ist(DT(2026, 1, 15, 3, 45))   # UTC
        summer = scan.to_ist(DT(2026, 7, 15, 3, 45))   # UTC
        self.assertEqual(winter, DT(2026, 1, 15, 9, 15))
        self.assertEqual(summer, DT(2026, 7, 15, 9, 15))  # same offset: no daylight saving, ever

    def test_weekend_is_not_a_trading_day(self):
        ok, why = scan.trading_day(D(2026, 12, 5))  # a Saturday
        self.assertFalse(ok)
        self.assertEqual(why, "weekend")

    def test_republic_day_is_a_holiday(self):
        ok, why = scan.trading_day(D(2026, 1, 26))
        self.assertFalse(ok)
        self.assertIn("Republic Day", why)

    def test_ordinary_weekday_is_a_trading_day(self):
        ok, _ = scan.trading_day(D(2026, 12, 3))  # a Thursday, not in NSE_HOLIDAYS
        self.assertTrue(ok)
        self.assertEqual(scan.session(D(2026, 12, 3)), (scan.OPEN, scan.CLOSE))

    def test_session_is_nine_fifteen_to_three_thirty(self):
        self.assertEqual(scan.OPEN, datetime.time(9, 15))
        self.assertEqual(scan.CLOSE, datetime.time(15, 30))

    def test_parse_now_accepts_single_digit_hour(self):
        # NSE opens at 9:15, so this form is routine input here, unlike the US (9:30, 16:00).
        utc = scan.parse_now("2026-12-03 9:45")
        self.assertEqual(scan.to_ist(utc), DT(2026, 12, 3, 9, 45))

    def test_parse_now_rejects_garbage(self):
        with self.assertRaises(scan.ScanError):
            scan.parse_now("not a time")


class HolidayCalendar(unittest.TestCase):
    """The full, officially-sourced 2026 calendar -- see the NSE_HOLIDAYS/BSE_HOLIDAYS
    comments in scan.py for the exact circular references this was read from."""

    def test_nse_holiday_count_and_a_sample_of_dates(self):
        self.assertEqual(len(scan.NSE_HOLIDAYS), 15)
        for d, name in {"2026-03-03": "Holi", "2026-10-20": "Dussehra",
                        "2026-11-24": "Guru Nanak", "2026-12-25": "Christmas"}.items():
            self.assertIn(name.split()[0], scan.NSE_HOLIDAYS[d], d)

    def test_bse_has_one_extra_holiday_mcgm_election_day(self):
        self.assertEqual(len(scan.BSE_HOLIDAYS), len(scan.NSE_HOLIDAYS) + 1)
        self.assertIn("2026-01-15", scan.BSE_HOLIDAYS)
        self.assertNotIn("2026-01-15", scan.NSE_HOLIDAYS)

    def test_mcgm_election_day_closes_bse_but_not_nse(self):
        day = D(2026, 1, 15)  # a Thursday
        nse_ok, _ = scan.trading_day(day, "nse")
        bse_ok, bse_why = scan.trading_day(day, "bse")
        self.assertTrue(nse_ok)
        self.assertFalse(bse_ok)
        self.assertIn("MCGM", bse_why)

    def test_holidays_falling_on_a_weekend_are_not_double_listed(self):
        # NSE/BSE's own circulars list these separately as "falls on Sat/Sun"; they are not
        # duplicated into the holiday dicts since the weekend check already covers them.
        for d in ("2026-02-15", "2026-03-21", "2026-08-15"):
            self.assertNotIn(d, scan.NSE_HOLIDAYS, d)

    def test_muhurat_trading_is_a_special_session_not_a_holiday_entry(self):
        self.assertIn("2026-11-08", scan.MUHURAT_TRADING)
        self.assertNotIn("2026-11-08", scan.NSE_HOLIDAYS)
        self.assertNotIn("2026-11-08", scan.BSE_HOLIDAYS)

    def test_muhurat_date_is_still_reported_as_not_a_regular_session(self):
        # Nov 8 2026 is a Sunday: this toolkit's 9:15 opening-range math does not apply to
        # Muhurat's 14:20-15:30 window, so it correctly says "not a regular session" --
        # but the reason names the special session instead of just "weekend".
        ok, why = scan.trading_day(D(2026, 11, 8))
        self.assertFalse(ok)
        self.assertIn("Muhurat", why)
        self.assertIn("14:20", why)

    def test_no_invented_2027_dates(self):
        # Neither exchange had published a 2027 circular as of this writing -- confirmed by
        # checking, not assumed. CALENDAR_YEARS must not claim a year with no real source.
        self.assertEqual(scan.CALENDAR_YEARS, (2026,))
        self.assertFalse(any(d.startswith("2027") for d in scan.NSE_HOLIDAYS))
        self.assertFalse(any(d.startswith("2027") for d in scan.BSE_HOLIDAYS))

    def test_calendar_caveat_only_fires_outside_calendar_years(self):
        self.assertEqual(scan.calendar_caveat(D(2026, 6, 1)), "")
        self.assertIn("2027", scan.calendar_caveat(D(2027, 6, 1)))


class InrFormatting(unittest.TestCase):
    def test_under_a_thousand_no_grouping(self):
        self.assertEqual(scan.format_inr(424.20), "424.20")

    def test_lakh_grouping(self):
        self.assertEqual(scan.format_inr(99999.99), "99,999.99")
        self.assertEqual(scan.format_inr(100000.0), "1,00,000.00")

    def test_crore_grouping(self):
        self.assertEqual(scan.format_inr(12345678.9), "1,23,45,678.90")

    def test_money_has_the_rupee_sign(self):
        self.assertEqual(scan.money(9178.0), "₹9,178.00")


class DailySetups(unittest.TestCase):
    def test_breakout_20d_fires_on_a_new_high(self):
        closes = [100.0 + i * 0.1 for i in range(30)]  # a steady grind up: today > the prior 20 closes
        tags, nums = scan.find_setups(closes)
        self.assertIn("breakout_20d", tags)

    def test_rsi_all_up_is_100(self):
        closes = [100.0 + i for i in range(20)]
        self.assertEqual(scan.rsi(closes), 100.0)

    def test_rsi_needs_enough_bars(self):
        self.assertIsNone(scan.rsi([1.0, 2.0, 3.0]))


class OpeningRangeBreakout(unittest.TestCase):
    """Exercised against the RELIANCE fixture: a 3-bar range (9:15-9:30), breakout
    confirmed at the 9:40 bar (closes 1406.0 above the 1403.0 range high), at 9:45."""

    def test_orb_offline_cli_finds_the_breakout(self):
        code, out, err = run(["orb", "--offline", SDIR, "--at", "9:45", "--min-price", "0", "--json", "--no-write"])
        self.assertEqual(code, 0, err)
        doc = json.loads(out)
        self.assertEqual(doc["hits"][0]["symbol"], "RELIANCE")
        self.assertEqual(doc["hits"][0]["at"], "9:45 AM")
        self.assertEqual(doc["hits"][0]["or_high"], 1403.0)
        self.assertEqual(doc["hits"][0]["or_low"], 1399.0)

    def test_orb_before_the_range_closes_is_an_error(self):
        code, out, err = run(["orb", "--offline", SDIR, "--at", "9:20", "--min-price", "0", "--json", "--no-write"])
        self.assertEqual(code, 1)
        self.assertIn("opening range runs 9:15", err)

    def test_or_minutes_must_be_a_multiple_of_five(self):
        with self.assertRaises(scan.ScanError):
            scan.orb_window(scan.parse_now("2026-12-03 9:45"), None, 7, None)


if __name__ == "__main__":
    unittest.main()
