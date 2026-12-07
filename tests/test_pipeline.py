"""Invariants for the processed dataset. Run: python -m unittest discover tests"""
import json
import os
import unittest

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AWARDS = os.path.join(ROOT, "data", "processed", "awards.csv")
if not os.path.exists(AWARDS):
    AWARDS += ".gz"
METRICS = os.path.join(ROOT, "findings", "metrics.json")


class TestProcessedAwards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df = pd.read_csv(AWARDS)
        cls.m = json.load(open(METRICS))

    def test_one_row_per_award(self):
        self.assertEqual(self.df["award_key"].duplicated().sum(), 0)

    def test_amounts_positive(self):
        self.assertTrue((self.df["award_amount"] > 0).all())

    def test_fiscal_years_in_scope(self):
        self.assertEqual(sorted(self.df["fiscal_year"].unique()), [2024, 2025])

    def test_fiscal_year_matches_start_date(self):
        d = pd.to_datetime(self.df["start_date"])
        fy = d.dt.year + (d.dt.month >= 10)
        self.assertTrue((fy == self.df["fiscal_year"]).all())

    def test_durations_sane(self):
        dur = self.df["duration_days"].dropna()
        self.assertGreater(len(dur), 0)
        self.assertTrue((dur >= 0).all())
        self.assertTrue((dur <= 365 * 25).all())

    def test_offers_are_positive_where_present(self):
        o = self.df["offers"].dropna()
        self.assertTrue((o >= 1).all())

    def test_size_band_shares_sum_to_100(self):
        total = sum(b["share_of_awards_pct"] for b in self.m["size_bands"])
        self.assertAlmostEqual(total, 100.0, delta=0.5)

    def test_offers_distribution_sums_to_sample(self):
        total = sum(b["awards"] for b in self.m["competition"]["offers_distribution"])
        self.assertEqual(total, self.m["competition"]["sample_size"])

    def test_headline_totals_match_data(self):
        self.assertAlmostEqual(self.m["coverage"]["awards"], len(self.df), delta=0)
        self.assertAlmostEqual(self.m["coverage"]["total_obligated_usd"],
                               float(self.df["award_amount"].sum()), delta=1.0)

    def test_concentration_is_a_share(self):
        for key in ("top_1pct_of_awards_share_of_value", "top_10pct_of_awards_share_of_value",
                    "top_10_recipients_share_of_value"):
            self.assertGreater(self.m["concentration"][key], 0)
            self.assertLessEqual(self.m["concentration"][key], 100)


if __name__ == "__main__":
    unittest.main()
