import datetime
import unittest
from decimal import Decimal

from _load import load

exit_ = load("trader-exit-india", "exit")

DT = datetime.datetime
D = datetime.date


class Time(unittest.TestCase):
    def test_parse_now_accepts_single_digit_hour(self):
        utc = exit_.parse_now("2026-12-03 9:45")
        self.assertEqual(exit_.to_ist(utc), DT(2026, 12, 3, 9, 45))

    def test_session_is_nine_fifteen_to_three_thirty(self):
        self.assertEqual(exit_.session(D(2026, 12, 3)), (exit_.OPEN, exit_.CLOSE))

    def test_holiday_closes_the_market(self):
        self.assertIsNone(exit_.session(D(2026, 1, 26)))


class HolidayCalendar(unittest.TestCase):
    def test_bse_has_one_extra_holiday(self):
        self.assertEqual(len(exit_.BSE_HOLIDAYS), len(exit_.NSE_HOLIDAYS) + 1)

    def test_mcgm_election_day_closes_bse_but_not_nse(self):
        day = D(2026, 1, 15)
        self.assertIsNotNone(exit_.session(day, "nse"))
        self.assertIsNone(exit_.session(day, "bse"))

    def test_muhurat_date_is_in_its_own_dict_not_the_holiday_lists(self):
        self.assertIn("2026-11-08", exit_.MUHURAT_TRADING)
        self.assertNotIn("2026-11-08", exit_.NSE_HOLIDAYS)

    def test_no_invented_2027_dates(self):
        self.assertEqual(exit_.CALENDAR_YEARS, (2026,))
        self.assertFalse(any(d.startswith("2027") for d in exit_.NSE_HOLIDAYS))


class InrFormatting(unittest.TestCase):
    def test_money_has_the_rupee_sign_and_lakh_grouping(self):
        self.assertEqual(exit_.money(Decimal("123456.70")), "₹1,23,456.70")


class TickRounding(unittest.TestCase):
    """NSE's standard tick is 5 paise, not 1 paisa."""

    def test_floor_cents_rounds_down_to_the_nearest_five_paise(self):
        self.assertEqual(exit_.floor_cents("1406.1465"), Decimal("1406.10"))

    def test_cents_rounds_half_up_to_the_nearest_five_paise(self):
        self.assertEqual(exit_.cents("1406.1465"), Decimal("1406.15"))

    def test_an_already_aligned_price_is_unchanged(self):
        self.assertEqual(exit_.floor_cents("9133.25"), Decimal("9133.25"))
        self.assertEqual(exit_.cents("9133.25"), Decimal("9133.25"))


class Compute(unittest.TestCase):
    def test_or_mid_stop_and_2r_target(self):
        c = exit_.compute(1406.0, "or_mid", None, "r", Decimal("2"), or_high=1403.0, or_low=1399.0)
        self.assertEqual(c["stop"], Decimal("1401.00"))   # (1403+1399)/2 = 1401.00, already a 5p tick
        self.assertEqual(c["risk"], Decimal("5.00"))
        self.assertEqual(c["target"], Decimal("1416.00"))  # entry + 2 * risk = 1406 + 2*5

    def test_pct_stop_rounds_down_to_the_tick(self):
        c = exit_.compute(1420.37, "pct", Decimal("1"), "r", Decimal("1"))
        # 1420.35 * 0.99 = 1406.1465 -> floored to the nearest 5 paise
        self.assertEqual(c["stop"], Decimal("1406.10"))

    def test_stop_at_or_above_entry_is_refused(self):
        with self.assertRaises(exit_.PlanError):
            exit_.compute(1400.0, "price", Decimal("1400.0"), "r", Decimal("1"))

    def test_target_at_or_below_entry_is_refused(self):
        with self.assertRaises(exit_.PlanError):
            exit_.compute(1400.0, "price", Decimal("1390.0"), "price", Decimal("1390.0"))

    def test_too_tight_a_stop_is_refused_as_spread_noise(self):
        with self.assertRaises(exit_.PlanError):
            exit_.compute(1400.0, "price", Decimal("1399.99"), "r", Decimal("1"))

    def test_short_side_is_refused_at_gather(self):
        class A(object):
            symbol, side, from_path = "RELIANCE", "short", None
            entry, or_high, or_low = 1400.0, None, None
        with self.assertRaises(exit_.PlanError):
            exit_.gather(A())


class FlatBy(unittest.TestCase):
    def test_default_flat_by_is_ten_minutes_before_the_close(self):
        t, note = exit_.resolve_flat_by(D(2026, 12, 3), None, {}, None)
        self.assertEqual(t, "15:20")

    def test_flat_by_at_or_after_close_is_refused(self):
        with self.assertRaises(exit_.PlanError):
            exit_.resolve_flat_by(D(2026, 12, 3), "15:30", {}, None)

    def test_entry_at_or_after_flat_by_is_refused(self):
        with self.assertRaises(exit_.PlanError):
            exit_.resolve_flat_by(D(2026, 12, 3), "15:20", {}, datetime.time(15, 25))

    def test_exchange_selects_the_holiday_calendar(self):
        # On BSE's MCGM Election Day there is no session to validate flat_by against, so it
        # is accepted as-is; on NSE the same date is an ordinary trading day.
        day = D(2026, 1, 15)
        t_bse, _ = exit_.resolve_flat_by(day, None, {}, None, "bse")
        t_nse, _ = exit_.resolve_flat_by(day, None, {}, None, "nse")
        self.assertEqual(t_bse, "15:20")
        self.assertEqual(t_nse, "15:20")


if __name__ == "__main__":
    unittest.main()
