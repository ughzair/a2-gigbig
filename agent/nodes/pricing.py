"""Pricing Strategist: market statistics, client budget and the user's floor."""
from __future__ import annotations

from agent.handoffs import PriceQuote
from agent.settings import policy


def quote(job: dict, profile: dict, market: dict, fit: float) -> PriceQuote:
    hours = job.get("hours") or 20
    rates = [r["median_hourly"] for r in market.get("skills", {}).values()]
    rate = sum(rates) / len(rates) if rates else profile["hourly_rate"]
    amount = rate * hours
    budget = job.get("budget")
    if budget:  # lean towards the client's budget without leaving the market band
        amount = min(max(budget * 0.95, amount * 0.85), amount * 1.15)
    amount = max(amount, profile["min_budget"])
    rules = policy()["connects"]
    connects = job.get("connects_cost", 8) + rules.get("surcharge", 0)
    # Expected value check: assumed 15% base reply rate, a Connect valued at $0.15.
    worth = connects <= rules["max_per_proposal"] and amount * 0.15 * fit >= connects * 1.5
    return PriceQuote(
        amount=round(amount, -1), low=round(rate * hours * 0.8, -1),
        high=round(rate * hours * 1.2, -1), connects=connects, worth_connects=worth,
        rationale=(f"Market median about ${rate:.0f}/h over {hours} h; client budget "
                   f"${budget}; your floor ${profile['min_budget']}."))
