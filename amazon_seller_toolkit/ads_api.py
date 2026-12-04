"""A thin Amazon Ads API client (Sponsored Products and friends).

Every Ads call needs the LWA access token, your Ads client ID and, for
account-level calls, a profile ID in the ``Amazon-Advertising-API-Scope``
header. Content types differ by endpoint, so you can pass them through.
"""

from __future__ import annotations

import json

from .http import ApiError, Transport, build_url, request_with_retry, urllib_transport
from .lwa import TokenProvider

ADS_API_ENDPOINTS = {
    "na": "https://advertising-api.amazon.com",
    "eu": "https://advertising-api-eu.amazon.com",
    "fe": "https://advertising-api-fe.amazon.com",
}


class AdsApiClient:
    def __init__(self, tokens: TokenProvider, region: str = "na", profile_id: str | int | None = None,
                 transport: Transport = urllib_transport, **retry_opts):
        if region not in ADS_API_ENDPOINTS:
            raise ValueError(f"region must be one of {sorted(ADS_API_ENDPOINTS)}")
        self.region = region
        self.base = ADS_API_ENDPOINTS[region]
        self.profile_id = profile_id
        self._tokens = tokens
        self._transport = transport
        self._retry = retry_opts

    def with_profile(self, profile_id: str | int) -> "AdsApiClient":
        return AdsApiClient(self._tokens, self.region, profile_id, self._transport, **self._retry)

    def request(self, method: str, path: str, body=None, *, params: dict | None = None,
                content_type: str = "application/json", accept: str | None = None):
        headers = {
            "Authorization": f"Bearer {self._tokens.token()}",
            "Amazon-Advertising-API-ClientId": self._tokens.client_id,
            "Content-Type": content_type,
            "Accept": accept or content_type,
        }
        if self.profile_id is not None:
            headers["Amazon-Advertising-API-Scope"] = str(self.profile_id)
        data = json.dumps(body).encode() if body is not None else None
        resp = request_with_retry(self._transport, method, build_url(self.base, path, params),
                                  headers, data, **self._retry)
        if resp.status >= 400:
            raise ApiError(resp.status, resp.body)
        return resp.json() if resp.body else None

    def profiles(self) -> list[dict]:
        """List every advertising profile the token can reach."""
        return self.request("GET", "/v2/profiles")

    def sp_campaigns(self, state_filter=("ENABLED", "PAUSED")) -> list[dict]:
        """List Sponsored Products campaigns (v3), following nextToken."""
        ct = "application/vnd.spCampaign.v3+json"
        out, token = [], None
        while True:
            body = {"stateFilter": {"include": list(state_filter)}, "maxResults": 100}
            if token:
                body["nextToken"] = token
            data = self.request("POST", "/sp/campaigns/list", body, content_type=ct)
            out.extend(data.get("campaigns", []))
            token = data.get("nextToken")
            if not token:
                return out
