"""Per-unit profit, TACoS and ACoS maths.

All money values are plain floats in the marketplace currency. Nothing here
calls Amazon: you pass in the fees you already know (for example the FBA
fulfillment fee from your fee preview report or the SP-API Product Fees API).
"""

from __future__ import annotations

from dataclasses import dataclass, asdict

#: Most Amazon categories charge a 15% referral fee. Several categories use
#: other rates or tiers, so always pass the real rate when you know it.
DEFAULT_REFERRAL_RATE = 0.15


def _ratio(numerator: float, denominator: float) -> float | None:
    """Return numerator/denominator, or None when the denominator is zero."""
    if not denominator:
        return None
    return numerator / denominator


def tacos(ad_spend: float, total_sales: float) -> float | None:
    """Total Advertising Cost of Sales: ad spend / ALL sales (organic + ad)."""
    return _ratio(ad_spend, total_sales)


def acos(ad_spend: float, ad_sales: float) -> float | None:
    """Advertising Cost of Sales: ad spend / sales attributed to ads."""
    return _ratio(ad_spend, ad_sales)


def break_even_acos(price: float, profit_before_ads: float) -> float | None:
    """ACoS at which an ad-driven sale makes exactly zero profit."""
    return _ratio(profit_before_ads, price)


@dataclass(frozen=True)
class UnitEconomics:
    price: float
    referral_fee: float
    fulfillment_cost: float
    cogs: float
    other_costs: float
    ad_cost_per_unit: float
    profit_before_ads: float
    profit: float
    margin: float | None
    break_even_acos: float | None
    roi: float | None

    def as_dict(self) -> dict:
        return asdict(self)


def unit_economics(
    price: float,
    cogs: float,
    *,
    fulfillment: str = "FBA",
    fba_fee: float | None = None,
    shipping_cost: float = 0.0,
    shipping_charged: float = 0.0,
    referral_rate: float = DEFAULT_REFERRAL_RATE,
    min_referral_fee: float = 0.30,
    other_costs: float = 0.0,
    ad_cost_per_unit: float = 0.0,
) -> UnitEconomics:
    """Work out profit for one unit sold.

    * ``fulfillment="FBA"`` requires ``fba_fee`` (take it from the account's
      fee preview; it depends on size tier and weight).
    * ``fulfillment="FBM"`` uses ``shipping_cost`` (what you pay the carrier)
      and ``shipping_charged`` (what the buyer pays you for shipping).
    * Referral fee is charged on the total the buyer pays (item + shipping),
      with a per-item minimum (``min_referral_fee``, $0.30 in most US
      categories).
    """
    if price < 0 or cogs < 0:
        raise ValueError("price and cogs must not be negative")
    if not 0 <= referral_rate < 1:
        raise ValueError("referral_rate must be a fraction, e.g. 0.15")

    mode = fulfillment.upper()
    if mode == "FBA":
        if fba_fee is None:
            raise ValueError("fba_fee is required for FBA")
        fulfillment_cost = fba_fee
        buyer_total = price
        shipping_income = 0.0
    elif mode == "FBM":
        fulfillment_cost = shipping_cost
        buyer_total = price + shipping_charged
        shipping_income = shipping_charged
    else:
        raise ValueError("fulfillment must be 'FBA' or 'FBM'")

    referral_fee = max(buyer_total * referral_rate, min_referral_fee) if buyer_total else 0.0
    revenue = price + shipping_income
    profit_before_ads = revenue - referral_fee - fulfillment_cost - cogs - other_costs
    profit = profit_before_ads - ad_cost_per_unit

    return UnitEconomics(
        price=price,
        referral_fee=round(referral_fee, 4),
        fulfillment_cost=fulfillment_cost,
        cogs=cogs,
        other_costs=other_costs,
        ad_cost_per_unit=ad_cost_per_unit,
        profit_before_ads=round(profit_before_ads, 4),
        profit=round(profit, 4),
        margin=_ratio(profit, revenue),
        break_even_acos=break_even_acos(revenue, profit_before_ads),
        roi=_ratio(profit, cogs),
    )
