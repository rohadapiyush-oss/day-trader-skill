import datetime
import json
import os
import unittest

from _load import load, FIX

entry = load("trader-entry-india", "entry")

SDIR = os.path.join(FIX, "trader-entry-india")
RELIANCE = os.path.join(SDIR, "RELIANCE-5m-2026-12-03.json")
DT = datetime.datetime


def chart():
    with open(RELIANCE, encoding="utf-8") as fh:
        return entry.parse_chart(fh.read(), "RELIANCE", "nse")


class Suffix(unittest.TestCase):
    """Yahoo returns the symbol as RELIANCE.NS; the tool's own symbol stays plain."""

    def test_parse_chart_strips_the_ns_suffix(self):
        ch = chart()
        self.assertEqual(ch["symbol"], "RELIANCE")

    def test_get_chart_validates_against_the_plain_symbol(self):
        ch = entry.get_chart("RELIANCE", "5m", offline=RELIANCE)
        self.assertEqual(ch["symbol"], "RELIANCE")

    def test_yahoo_symbol_appends_the_right_suffix(self):
        self.assertEqual(entry.yahoo_symbol("RELIANCE", "nse"), "RELIANCE.NS")
        self.assertEqual(entry.yahoo_symbol("RELIANCE", "bse"), "RELIANCE.BO")


class Time(unittest.TestCase):
    def test_parse_now_accepts_single_digit_hour_with_date(self):
        utc = entry.parse_now("2026-12-03 9:45")
        self.assertEqual(entry.to_ist(utc), DT(2026, 12, 3, 9, 45))

    def test_parse_now_accepts_bare_single_digit_hour(self):
        utc = entry.parse_now("9:45")
        self.assertEqual(entry.to_ist(utc).time(), datetime.time(9, 45))

    def test_session_is_nine_fifteen_to_three_thirty(self):
        self.assertEqual(entry.session(datetime.date(2026, 12, 3)), (entry.OPEN, entry.CLOSE))

    def test_holiday_closes_the_market(self):
        self.assertIsNone(entry.session(datetime.date(2026, 1, 26)))  # Republic Day


class HolidayCalendar(unittest.TestCase):
    def test_bse_has_one_extra_holiday(self):
        self.assertEqual(len(entry.BSE_HOLIDAYS), len(entry.NSE_HOLIDAYS) + 1)
        self.assertIn("2026-01-15", entry.BSE_HOLIDAYS)

    def test_mcgm_election_day_closes_bse_but_not_nse(self):
        day = datetime.date(2026, 1, 15)
        self.assertIsNotNone(entry.session(day, "nse"))
        self.assertIsNone(entry.session(day, "bse"))

    def test_muhurat_date_is_not_a_regular_session_but_is_named(self):
        ok, why = entry.trading_day(datetime.date(2026, 11, 8))
        self.assertFalse(ok)
        self.assertIn("Muhurat", why)

    def test_no_invented_2027_dates(self):
        self.assertEqual(entry.CALENDAR_YEARS, (2026,))
        self.assertFalse(any(d.startswith("2027") for d in entry.NSE_HOLIDAYS))


class Evaluate(unittest.TestCase):
    """The RELIANCE fixture: range 9:15-9:30 (high 1403.0, low 1399.0), the 9:35
    bar (close 1402.5) stays under the range, the 9:40 bar (close 1406.0) triggers."""

    def test_pre_open_is_waiting(self):
        res = entry.evaluate(chart(), entry.ist_to_utc(DT(2026, 12, 3, 9, 0)))
        self.assertEqual(res["status"], "waiting")
        self.assertEqual(res["phase"], "pre-open")

    def test_range_still_forming(self):
        res = entry.evaluate(chart(), entry.ist_to_utc(DT(2026, 12, 3, 9, 20)))
        self.assertEqual(res["phase"], "forming")

    def test_waiting_before_the_trigger_bar(self):
        res = entry.evaluate(chart(), entry.ist_to_utc(DT(2026, 12, 3, 9, 37)))
        self.assertEqual(res["status"], "waiting")
        self.assertEqual(res["opening_range"]["high"], 1403.0)
        self.assertEqual(res["opening_range"]["low"], 1399.0)

    def test_triggered_at_the_9_45_bar_close(self):
        res = entry.evaluate(chart(), entry.ist_to_utc(DT(2026, 12, 3, 9, 46)))
        self.assertEqual(res["status"], "triggered")
        self.assertEqual(res["trigger"]["price"], 1406.0)
        self.assertEqual(res["trigger"]["time"], "9:45 AM")
        self.assertEqual(res["level"], 1403.0)

    def test_bse_only_holiday_closes_evaluate_on_bse_but_not_nse(self):
        # Jan 15 2026 is an ordinary NSE weekday (trading_day passes, so evaluate() goes on
        # to look for bars -- the fixture's bars are from a different day, so it reports "no
        # bars", not "closed"). On BSE the same date is a holiday: evaluate() refuses before
        # ever looking at bars, with a closed-market reason naming it.
        jan15 = entry.ist_to_utc(DT(2026, 1, 15, 10, 0))
        nse_res = entry.evaluate(chart(), jan15, exchange="nse")
        bse_res = entry.evaluate(chart(), jan15, exchange="bse")
        self.assertNotIn("closed today", nse_res["reason"])
        self.assertEqual(bse_res["status"], "no-data")
        self.assertIn("closed today", bse_res["reason"])
        self.assertIn("MCGM", bse_res["reason"])

    def test_entry_doc_schema_and_inr_price(self):
        res = entry.evaluate(chart(), entry.ist_to_utc(DT(2026, 12, 3, 9, 46)))
        doc = entry.entry_doc(res, entry.ist_to_utc(DT(2026, 12, 3, 9, 46)), "nse")
        self.assertEqual(doc["symbol"], "RELIANCE")
        self.assertEqual(doc["market"], "IN")
        self.assertEqual(doc["exchange"], "NSE")
        self.assertEqual(doc["price"], 1406.0)
        self.assertEqual(doc["status"], "triggered")

    def test_level_setup_with_inr_price_in_the_reason(self):
        res = entry.evaluate(chart(), entry.ist_to_utc(DT(2026, 12, 3, 9, 37)), setup="level", level=1500.0)
        self.assertEqual(res["status"], "waiting")
        self.assertIn("₹", res["reason"])

class Opts(unittest.TestCase):
    """_opts() is where check/watch/watchlist validate their shared flags."""

    class _Args(object):
        def __init__(self, **kw):
            self.setup, self.level, self.min_volume_x, self.side = "orb", None, None, "buy"
            self.or_minutes, self.interval = 15, "5m"
            self.__dict__.update(kw)

    def test_short_side_is_refused(self):
        with self.assertRaises(entry.EntryError):
            entry._opts(self._Args(side="short"), {})

    def test_level_without_a_setup_level_is_refused(self):
        with self.assertRaises(entry.EntryError):
            entry._opts(self._Args(level=1500.0), {})  # setup is still "orb"


if __name__ == "__main__":
    unittest.main()
