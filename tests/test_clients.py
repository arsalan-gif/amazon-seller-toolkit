import json
import unittest
import urllib.parse

from amazon_seller_toolkit import AdsApiClient, LwaCredentials, SpApiClient, TokenProvider
from amazon_seller_toolkit.http import ApiError, Response, request_with_retry
from amazon_seller_toolkit.sp_api import marketplace


class FakeTransport:
    """Records calls and replays canned responses keyed by URL substring."""

    def __init__(self, routes):
        self.routes = routes  # list of (substring, [Response, ...])
        self.calls = []

    def __call__(self, method, url, headers, body):
        self.calls.append((method, url, headers, body))
        for key, responses in self.routes:
            if key in url:
                return responses.pop(0) if len(responses) > 1 else responses[0]
        raise AssertionError(f"unexpected call {url}")


def ok(data, status=200, headers=None):
    return Response(status, headers or {}, json.dumps(data).encode())


TOKEN = ("auth/o2/token", [ok({"access_token": "tok-1", "expires_in": 3600})])
CREDS = LwaCredentials("client-id", "client-secret", "refresh")


class TokenTests(unittest.TestCase):
    def test_caches_until_expiry(self):
        now = [1000.0]
        t = FakeTransport([TOKEN])
        p = TokenProvider(CREDS, t, clock=lambda: now[0])
        self.assertEqual(p.token(), "tok-1")
        p.token()
        self.assertEqual(len(t.calls), 1)
        form = urllib.parse.parse_qs(t.calls[0][3].decode())
        self.assertEqual(form["grant_type"], ["refresh_token"])
        now[0] += 3590
        p.token()
        self.assertEqual(len(t.calls), 2)

    def test_secret_not_in_repr(self):
        self.assertNotIn("client-secret", repr(CREDS))
        self.assertNotIn("refresh", repr(CREDS).replace("refresh_token", ""))


class RetryTests(unittest.TestCase):
    def test_backs_off_on_429(self):
        slept = []
        t = FakeTransport([("x", [ok({}, 429, {"Retry-After": "2"}), ok({}, 503), ok({"a": 1})])])
        r = request_with_retry(t, "GET", "https://x", {}, sleep=slept.append, base_delay=0.5)
        self.assertEqual(r.json(), {"a": 1})
        self.assertEqual(slept, [2.0, 1.0])

    def test_gives_up(self):
        t = FakeTransport([("x", [ok({}, 429)])])
        r = request_with_retry(t, "GET", "https://x", {}, max_retries=2, sleep=lambda s: None)
        self.assertEqual(r.status, 429)


class SpApiTests(unittest.TestCase):
    def test_headers_and_pagination(self):
        t = FakeTransport([TOKEN, ("/fba/inventory", [
            ok({"payload": {"inventorySummaries": [{"sellerSku": "A"}]}, "pagination": {"nextToken": "n2"}}),
            ok({"payload": {"inventorySummaries": [{"sellerSku": "B"}]}}),
        ])])
        c = SpApiClient(TokenProvider(CREDS, t), "na", transport=t)
        mid, region = marketplace("us")
        self.assertEqual(region, "na")
        skus = [i["sellerSku"] for i in c.fba_inventory(mid)]
        self.assertEqual(skus, ["A", "B"])
        _, url, headers, _ = t.calls[1]
        self.assertTrue(url.startswith("https://sellingpartnerapi-na.amazon.com/fba/inventory/v1/summaries?"))
        self.assertEqual(headers["x-amz-access-token"], "tok-1")
        self.assertIn("nextToken=n2", t.calls[2][1])

    def test_listing_quotes_sku(self):
        t = FakeTransport([TOKEN, ("/listings/", [ok({"sku": "a/b"})])])
        c = SpApiClient(TokenProvider(CREDS, t), "eu", transport=t)
        c.listing("SELLER", "a/b c", "A1F83G8C2ARO7P")
        self.assertIn("/items/SELLER/a%2Fb%20c?", t.calls[1][1])
        self.assertIn("includedData=summaries%2Cattributes%2Cissues", t.calls[1][1])

    def test_errors_raise(self):
        t = FakeTransport([TOKEN, ("/orders", [ok({"errors": []}, 403)])])
        c = SpApiClient(TokenProvider(CREDS, t), transport=t)
        with self.assertRaises(ApiError):
            list(c.orders("ATVPDKIKX0DER", "2026-01-01T00:00:00Z"))

    def test_bad_region(self):
        with self.assertRaises(ValueError):
            SpApiClient(TokenProvider(CREDS), "xx")
        with self.assertRaises(ValueError):
            marketplace("ZZ")


class AdsApiTests(unittest.TestCase):
    def test_profile_header_and_campaign_paging(self):
        t = FakeTransport([TOKEN, ("/sp/campaigns/list", [
            ok({"campaigns": [{"campaignId": "1"}], "nextToken": "p2"}),
            ok({"campaigns": [{"campaignId": "2"}]}),
        ])])
        c = AdsApiClient(TokenProvider(CREDS, t), "eu", transport=t).with_profile(123)
        self.assertEqual([x["campaignId"] for x in c.sp_campaigns()], ["1", "2"])
        _, url, headers, body = t.calls[2]
        self.assertTrue(url.startswith("https://advertising-api-eu.amazon.com/"))
        self.assertEqual(headers["Amazon-Advertising-API-Scope"], "123")
        self.assertEqual(headers["Amazon-Advertising-API-ClientId"], "client-id")
        self.assertEqual(headers["Content-Type"], "application/vnd.spCampaign.v3+json")
        self.assertEqual(json.loads(body)["nextToken"], "p2")


if __name__ == "__main__":
    unittest.main()
