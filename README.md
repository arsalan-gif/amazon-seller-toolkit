# amazon-seller-toolkit

Small, dependency-free Python helpers for Amazon sellers and the agencies that manage their accounts.

We run Amazon accounts day to day at Embarc, and the same few pieces of code kept getting rewritten: per-unit profit and TACoS maths, a quick listing health check, and the plumbing for the Selling Partner API (SP-API) and the Amazon Ads API. This repo is those pieces, cleaned up, tested and MIT-licensed.

- **Profit and TACoS calculator** for FBA and FBM: referral fee (15% default, configurable, with the per-item minimum), FBA fee from your account, FBM shipping cost and shipping charged, COGS, ad cost per unit, margin, ROI and break-even ACoS.
- **Listing health checker** that works offline on content you already have: title length and banned characters, keyword stuffing, bullets, backend search-term byte limit, image count and zoom size, A+/description, rating and review count. Gives findings plus a 0-100 score. Every limit is configurable.
- **SP-API client**: Login with Amazon token refresh and caching, regional endpoints, marketplace ID lookup, retry with backoff on throttling (429) and 5xx, pagination, and helpers for FBA inventory, orders, listings and fee estimates.
- **Amazon Ads API client**: the same token handling, the client-ID and profile-scope headers, profile listing and Sponsored Products v3 campaign listing with paging.

Python 3.10+, standard library only.

## Install

```bash
pip install git+https://github.com/arsalan-gif/amazon-seller-toolkit
```

## Command line

```bash
# FBA: price 29.99, landed cost 6.00, FBA fee 5.77, $3 of ads per unit
amazon-seller-toolkit profit --price 29.99 --cogs 6 --fba-fee 5.77 --ad-cost-per-unit 3
# Referral fee            4.50
# Fulfillment             5.77
# Profit before ads      13.72
# Profit                 10.72
# Margin                 35.8%
# Break-even ACoS        45.8%

# FBM: you pay 6.50 to ship, the buyer pays 4.99 shipping
amazon-seller-toolkit profit --fulfillment FBM --price 24 --cogs 5 --shipping-cost 6.5 --shipping-charged 4.99

amazon-seller-toolkit tacos --ad-spend 1200 --total-sales 15000 --ad-sales 4800

amazon-seller-toolkit listing examples/listing.json   # exit code 1 if any errors
```

## Library

```python
from amazon_seller_toolkit import unit_economics, check_listing, Listing

r = unit_economics(29.99, 6.00, fba_fee=5.77, referral_rate=0.15)
print(r.profit, r.break_even_acos)

findings = check_listing(Listing(title="Acme Water Bottle, 32 oz", brand="Acme",
                                 bullets=["..."] * 5, image_sizes=[(2000, 2000)] * 7))
```

### SP-API and Ads API

Credentials come from your own developer app. Keep them in environment variables or a secret manager, never in code.

```python
from amazon_seller_toolkit import LwaCredentials, TokenProvider, SpApiClient, AdsApiClient
from amazon_seller_toolkit.sp_api import marketplace

tokens = TokenProvider(LwaCredentials.from_env())   # LWA_CLIENT_ID / LWA_CLIENT_SECRET / LWA_REFRESH_TOKEN
mid, region = marketplace("US")

sp = SpApiClient(tokens, region)
for item in sp.fba_inventory(mid):
    print(item["sellerSku"], item.get("totalQuantity"))

ads = AdsApiClient(TokenProvider(LwaCredentials.from_env("ADS_")), region)
profile = ads.profiles()[0]["profileId"]
campaigns = ads.with_profile(profile).sp_campaigns()
```

Anything not wrapped is one call away: `sp.request("GET", "/catalog/2022-04-01/items/B0...", {"marketplaceIds": mid})`.

## Notes on accuracy

Amazon changes fees and listing rules. Defaults here are a starting point: 15% is the most common referral rate but many categories differ; FBA fees depend on size tier and weight, so pass the fee from your own account or the Product Fees API. Listing limits follow Amazon's published title rules and common style-guide limits; check your category's style guide and adjust `Rules`.

## Tests

```bash
python -m unittest discover -s tests -v
```

The API clients are tested against a fake transport, so tests never touch the network or need credentials.

## License

MIT. Maintained by [Embarc](https://embarcconsulting.com), an Amazon agency.
