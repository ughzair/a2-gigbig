"""Decision node: skip, watch or bid, from thresholds in config."""
from agent.handoffs import BidDecision
from agent.settings import config


def decide(job: dict, risk: dict, fit: dict, profile: dict) -> BidDecision:
    t = config()["thresholds"]
    if risk["score"] >= t["maximum_risk_score"]:
        return BidDecision(action="skip", reasons=[f"High risk. {risk['explanation']}"])
    if job.get("budget") and job["budget"] < profile["min_budget"]:
        return BidDecision(action="skip", reasons=[
            f"Budget ${job['budget']} is below your floor ${profile['min_budget']}."])
    if fit["score"] >= t["minimum_fit_score"] and fit["evidence_ids"]:
        return BidDecision(action="bid", reasons=[fit["reasons"]])
    if fit["score"] >= t["watch_fit_score"]:
        return BidDecision(action="watch", reasons=["Fit is borderline. " + fit["reasons"]])
    return BidDecision(action="skip", reasons=["Low fit. " + fit["reasons"]])
