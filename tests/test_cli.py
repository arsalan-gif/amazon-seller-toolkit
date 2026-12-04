import io
import os
import unittest
from contextlib import redirect_stdout

from amazon_seller_toolkit.__main__ import main

EXAMPLE = os.path.join(os.path.dirname(__file__), "..", "examples", "listing.json")


class CliTests(unittest.TestCase):
    def run_cli(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(list(args))
        return code, buf.getvalue()

    def test_profit(self):
        code, out = self.run_cli("profit", "--price", "20", "--cogs", "5", "--fba-fee", "4")
        self.assertEqual(code, 0)
        self.assertIn("40.0%", out)

    def test_tacos(self):
        _, out = self.run_cli("tacos", "--ad-spend", "100", "--total-sales", "1000", "--ad-sales", "400")
        self.assertIn("TACoS 10.0%", out)
        self.assertIn("ACoS  25.0%", out)

    def test_listing_example_has_errors(self):
        code, out = self.run_cli("listing", EXAMPLE)
        self.assertEqual(code, 1)
        self.assertIn("title_word_repeats", out)


if __name__ == "__main__":
    unittest.main()
