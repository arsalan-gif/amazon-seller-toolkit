"""Login with Amazon (LWA) access tokens for the SP-API and the Ads API.

Both APIs take a short-lived access token minted from a long-lived refresh
token. ``TokenProvider`` caches the token and refreshes it a minute before it
expires. Credentials are never logged or written anywhere.
"""

from __future__ import annotations

import os
import time
import urllib.parse
from dataclasses import dataclass, field

from .http import ApiError, Transport, urllib_transport

LWA_TOKEN_URL = "https://api.amazon.com/auth/o2/token"


@dataclass(frozen=True)
class LwaCredentials:
    client_id: str
    client_secret: str = field(repr=False)
    refresh_token: str = field(repr=False)

    @classmethod
    def from_env(cls, prefix: str = "LWA_") -> "LwaCredentials":
        """Read ``LWA_CLIENT_ID``, ``LWA_CLIENT_SECRET`` and ``LWA_REFRESH_TOKEN``."""
        try:
            return cls(
                os.environ[prefix + "CLIENT_ID"],
                os.environ[prefix + "CLIENT_SECRET"],
                os.environ[prefix + "REFRESH_TOKEN"],
            )
        except KeyError as e:
            raise RuntimeError(f"missing environment variable {e.args[0]}") from None


class TokenProvider:
    def __init__(self, creds: LwaCredentials, transport: Transport = urllib_transport,
                 clock=time.time, token_url: str = LWA_TOKEN_URL):
        self._creds = creds
        self._transport = transport
        self._clock = clock
        self._token_url = token_url
        self._token: str | None = None
        self._expires_at = 0.0

    @property
    def client_id(self) -> str:
        return self._creds.client_id

    def token(self) -> str:
        if self._token and self._clock() < self._expires_at - 60:
            return self._token
        body = urllib.parse.urlencode({
            "grant_type": "refresh_token",
            "refresh_token": self._creds.refresh_token,
            "client_id": self._creds.client_id,
            "client_secret": self._creds.client_secret,
        }).encode()
        resp = self._transport("POST", self._token_url,
                               {"Content-Type": "application/x-www-form-urlencoded"}, body)
        if resp.status != 200:
            raise ApiError(resp.status, resp.body)
        data = resp.json()
        self._token = data["access_token"]
        self._expires_at = self._clock() + int(data.get("expires_in", 3600))
        return self._token
