"""A thin Selling Partner API client.

SP-API calls no longer need AWS SigV4 signing; an LWA access token in the
``x-amz-access-token`` header is enough. This client handles the token,
regional endpoints, throttling retries and pagination, and leaves the request
and response shapes to Amazon's documentation.
"""

from __future__ import annotations

import json
from typing import Iterator

from .http import ApiError, Transport, build_url, request_with_retry, urllib_transport
from .lwa import TokenProvider

SP_API_ENDPOINTS = {
    "na": "https://sellingpartnerapi-na.amazon.com",
    "eu": "https://sellingpartnerapi-eu.amazon.com",
    "fe": "https://sellingpartnerapi-fe.amazon.com",
}

# Public marketplace IDs -> SP-API region.
MARKETPLACES = {
    "US": ("ATVPDKIKX0DER", "na"), "CA": ("A2EUQ1WTGCTBG2", "na"),
    "MX": ("A1AM78C64UM0Y8", "na"), "BR": ("A2Q3Y263D00KWC", "na"),
    "UK": ("A1F83G8C2ARO7P", "eu"), "DE": ("A1PA6795UKMFR9", "eu"),
    "FR": ("A13V1IB3VIYZZH", "eu"), "IT": ("APJ6JRA9NG5V4", "eu"),
    "ES": ("A1RKKUPIHCS9HS", "eu"), "NL": ("A1805IZSGTT6HS", "eu"),
    "SE": ("A2NODRKZP88ZB9", "eu"), "PL": ("A1C3SOZRARQ6R3", "eu"),
    "BE": ("AMEN7PMS3EDWL", "eu"), "TR": ("A33AVAJ2PDY3EV", "eu"),
    "AE": ("A2VIGQ35RCS4UG", "eu"), "SA": ("A17E79C6D8DWNP", "eu"),
    "EG": ("ARBP9OOSHTCHU", "eu"), "IN": ("A21TJRUUN4KGV", "eu"),
    "JP": ("A1VC38T7YXB528", "fe"), "AU": ("A39IBJ37TRP1C6", "fe"),
    "SG": ("A19VAU5U5O7RUS", "fe"),
}


def marketplace(code: str) -> tuple[str, str]:
    """Return (marketplace_id, region) for a country code such as ``"US"``."""
    try:
        return MARKETPLACES[code.upper()]
    except KeyError:
        raise ValueError(f"unknown marketplace {code!r}") from None


class SpApiClient:
    def __init__(self, tokens: TokenProvider, region: str = "na",
                 transport: Transport = urllib_transport, **retry_opts):
        if region not in SP_API_ENDPOINTS:
            raise ValueError(f"region must be one of {sorted(SP_API_ENDPOINTS)}")
        self.base = SP_API_ENDPOINTS[region]
        self._tokens = tokens
        self._transport = transport
        self._retry = retry_opts

    def request(self, method: str, path: str, params: dict | None = None, body=None):
        headers = {
            "x-amz-access-token": self._tokens.token(),
            "Accept": "application/json",
            "User-Agent": "amazon-seller-toolkit/0.1 (Language=Python)",
        }
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        resp = request_with_retry(self._transport, method, build_url(self.base, path, params),
                                  headers, data, **self._retry)
        if resp.status >= 400:
            raise ApiError(resp.status, resp.body)
        return resp.json()

    def get(self, path: str, **params):
        return self.request("GET", path, params)

    def paginate(self, path: str, params: dict, items_key: str,
                 token_param: str = "nextToken") -> Iterator[dict]:
        """Yield items across pages. Handles ``nextToken`` in the payload, the
        top level, or ``pagination.nextToken`` (Listings and Catalog APIs)."""
        params = dict(params)
        while True:
            data = self.request("GET", path, params)
            payload = data.get("payload", data) if isinstance(data, dict) else {}
            yield from payload.get(items_key, [])
            nxt = (payload.get("nextToken") or payload.get("NextToken")
                   or (data.get("pagination") or {}).get("nextToken"))
            if not nxt:
                return
            params[token_param] = nxt

    # A few convenience calls that most agencies need on day one.

    def fba_inventory(self, marketplace_id: str) -> Iterator[dict]:
        return self.paginate("/fba/inventory/v1/summaries", {
            "granularityType": "Marketplace", "granularityId": marketplace_id,
            "marketplaceIds": marketplace_id, "details": "true",
        }, "inventorySummaries")

    def orders(self, marketplace_id: str, created_after: str) -> Iterator[dict]:
        return self.paginate("/orders/v0/orders", {
            "MarketplaceIds": marketplace_id, "CreatedAfter": created_after,
        }, "Orders", token_param="NextToken")

    def listing(self, seller_id: str, sku: str, marketplace_id: str,
                included=("summaries", "attributes", "issues")) -> dict:
        from urllib.parse import quote
        return self.get(f"/listings/2021-08-01/items/{seller_id}/{quote(sku, safe='')}",
                        marketplaceIds=marketplace_id, includedData=list(included))

    def fees_estimate(self, asin: str, marketplace_id: str, price: float,
                      currency: str = "USD", fba: bool = True) -> dict:
        body = {"FeesEstimateRequest": {
            "MarketplaceId": marketplace_id,
            "IsAmazonFulfilled": fba,
            "PriceToEstimateFees": {"ListingPrice": {"CurrencyCode": currency, "Amount": price}},
            "Identifier": f"est-{asin}",
        }}
        return self.request("POST", f"/products/fees/v0/items/{asin}/feesEstimate", body=body)
