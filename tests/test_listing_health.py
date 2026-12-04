import unittest

from amazon_seller_toolkit.listing_health import (
    Listing, Rules, check_bullets, check_images, check_listing, check_search_terms, check_title, score,
)


def codes(findings):
    return {f.code for f in findings}


class TitleTests(unittest.TestCase):
    def test_clean_title(self):
        self.assertEqual(check_title("Acme Water Bottle, 32 oz, Insulated", "Acme"), [])

    def test_too_long(self):
        self.assertIn("title_too_long", codes(check_title("Acme " + "x" * 200, "Acme")))

    def test_banned_chars_but_brand_allowed(self):
        self.assertIn("title_banned_chars", codes(check_title("Acme Bottle!", "Acme")))
        self.assertNotIn("title_banned_chars", codes(check_title("Yum! Snacks", "Yum!")))

    def test_word_repeats_ignore_stop_words(self):
        self.assertIn("title_word_repeats", codes(check_title("Acme Bottle Bottle Bottle", "Acme")))
        self.assertEqual(check_title("Acme Bottle for Gym for Work for Travel", "Acme"), [])

    def test_brand_first(self):
        self.assertIn("title_brand_not_first", codes(check_title("Water Bottle by Acme", "Acme")))

    def test_empty(self):
        self.assertEqual(codes(check_title("")), {"title_missing"})


class OtherChecks(unittest.TestCase):
    def test_bullets(self):
        self.assertIn("bullets_few", codes(check_bullets(["a", "b"])))
        self.assertIn("bullet_too_long", codes(check_bullets(["x" * 600] * 5)))
        self.assertIn("bullets_duplicate", codes(check_bullets(["same", "Same", "a", "b", "c"])))

    def test_search_terms_bytes(self):
        self.assertIn("search_terms_too_long", codes(check_search_terms("é" * 130)))  # 260 bytes
        self.assertNotIn("search_terms_too_long", codes(check_search_terms("e" * 200)))

    def test_images(self):
        self.assertEqual(codes(check_images([])), {"images_missing"})
        self.assertEqual(check_images([(2000, 2000)] * 7), [])
        self.assertIn("images_no_zoom", codes(check_images([(500, 500)] * 7)))

    def test_custom_rules(self):
        self.assertEqual(check_images([(2000, 2000)] * 3, Rules(min_images=3)), [])

    def test_full_listing_and_score(self):
        good = Listing(
            title="Acme Water Bottle, 32 oz, Insulated Stainless Steel",
            brand="Acme", bullets=[f"Benefit number {i}" for i in range(5)],
            search_terms="flask thermos hydration", image_sizes=[(2000, 2000)] * 7, has_a_plus=True,
            rating=4.6, review_count=120,
        )
        self.assertEqual(check_listing(good), [])
        self.assertEqual(score([]), 100)
        bad = check_listing(Listing(title="bottle!!!", rating=3.2, review_count=2))
        self.assertEqual(bad[0].severity, "error")
        self.assertLess(score(bad), 60)


if __name__ == "__main__":
    unittest.main()
