"""Command line: ``python -m amazon_seller_toolkit profit|tacos|listing ...``"""

from __future__ import annotations

import argparse
import json
import sys

from .listing_health import Listing, check_listing, score
from .profit import acos, tacos, unit_economics


def _pct(x):
    return "n/a" if x is None else f"{x * 100:.1f}%"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="amazon-seller-toolkit")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("profit", help="per-unit profit for FBA or FBM")
    p.add_argument("--price", type=float, required=True)
    p.add_argument("--cogs", type=float, required=True)
    p.add_argument("--fulfillment", choices=["FBA", "FBM"], default="FBA")
    p.add_argument("--fba-fee", type=float)
    p.add_argument("--shipping-cost", type=float, default=0.0)
    p.add_argument("--shipping-charged", type=float, default=0.0)
    p.add_argument("--referral-rate", type=float, default=0.15)
    p.add_argument("--other-costs", type=float, default=0.0)
    p.add_argument("--ad-cost-per-unit", type=float, default=0.0)
    p.add_argument("--json", action="store_true")

    t = sub.add_parser("tacos", help="TACoS and ACoS from totals")
    t.add_argument("--ad-spend", type=float, required=True)
    t.add_argument("--total-sales", type=float, required=True)
    t.add_argument("--ad-sales", type=float)

    lst = sub.add_parser("listing", help="check a listing JSON file (see examples/)")
    lst.add_argument("path")

    a = ap.parse_args(argv)
    if a.cmd == "profit":
        r = unit_economics(a.price, a.cogs, fulfillment=a.fulfillment, fba_fee=a.fba_fee,
                           shipping_cost=a.shipping_cost, shipping_charged=a.shipping_charged,
                           referral_rate=a.referral_rate, other_costs=a.other_costs,
                           ad_cost_per_unit=a.ad_cost_per_unit)
        if a.json:
            print(json.dumps(r.as_dict(), indent=2))
        else:
            print(f"Referral fee      {r.referral_fee:10.2f}")
            print(f"Fulfillment       {r.fulfillment_cost:10.2f}")
            print(f"Profit before ads {r.profit_before_ads:10.2f}")
            print(f"Profit            {r.profit:10.2f}")
            print(f"Margin            {_pct(r.margin):>10}")
            print(f"Break-even ACoS   {_pct(r.break_even_acos):>10}")
    elif a.cmd == "tacos":
        print(f"TACoS {_pct(tacos(a.ad_spend, a.total_sales))}")
        if a.ad_sales is not None:
            print(f"ACoS  {_pct(acos(a.ad_spend, a.ad_sales))}")
    else:
        with open(a.path, encoding="utf-8") as f:
            data = json.load(f)
        data["image_sizes"] = [tuple(x) for x in data.get("image_sizes", [])]
        findings = check_listing(Listing(**data))
        print(f"Score: {score(findings)}/100")
        for f in findings:
            print(f"[{f.severity}] {f.code}: {f.message}")
        return 1 if any(f.severity == "error" for f in findings) else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
