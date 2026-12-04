import unittest

from amazon_seller_toolkit.profit import acos, break_even_acos, tacos, unit_economics


class ProfitTests(unittest.TestCase):
    def test_fba_basic(self):
        r = unit_economics(20.0, 5.0, fba_fee=4.0)
        self.assertAlmostEqual(r.referral_fee, 3.0)
        self.assertAlmostEqual(r.profit, 8.0)
        self.assertAlmostEqual(r.margin, 0.4)
        self.assertAlmostEqual(r.break_even_acos, 0.4)
        self.assertAlmostEqual(r.roi, 1.6)

    def test_fba_requires_fee(self):
        with self.assertRaises(ValueError):
            unit_economics(20.0, 5.0)

    def test_fbm_referral_on_shipping(self):
        r = unit_economics(20.0, 5.0, fulfillment="FBM", shipping_cost=6.0, shipping_charged=4.0)
        self.assertAlmostEqual(r.referral_fee, 3.6)  # 15% of 24
        self.assertAlmostEqual(r.profit, 24 - 3.6 - 6 - 5)

    def test_min_referral_fee(self):
        r = unit_economics(1.0, 0.1, fba_fee=0.5)
        self.assertAlmostEqual(r.referral_fee, 0.30)

    def test_custom_referral_rate_and_ads(self):
        r = unit_economics(100.0, 30.0, fba_fee=10.0, referral_rate=0.08, ad_cost_per_unit=12.0)
        self.assertAlmostEqual(r.profit_before_ads, 52.0)
        self.assertAlmostEqual(r.profit, 40.0)

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            unit_economics(-1, 1, fba_fee=1)
        with self.assertRaises(ValueError):
            unit_economics(10, 1, fba_fee=1, referral_rate=15)
        with self.assertRaises(ValueError):
            unit_economics(10, 1, fulfillment="SFP")

    def test_ratios(self):
        self.assertAlmostEqual(tacos(100, 1000), 0.1)
        self.assertAlmostEqual(acos(100, 400), 0.25)
        self.assertIsNone(tacos(100, 0))
        self.assertIsNone(break_even_acos(0, 5))


if __name__ == "__main__":
    unittest.main()
