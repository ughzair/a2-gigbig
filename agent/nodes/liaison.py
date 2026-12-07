"""Client Liaison: classify intent and draft a reply."""
from __future__ import annotations

import json
import re

from agent import llm
from agent.guardrails import matches, strip_unsafe, wrap
from agent.nodes.compliance import enforce
from agent.settings import prompt


def classify(text: str) -> str:
    if matches(text, "scam_patterns") or matches(text, "injection_patterns"):
        return "scam_signal"
    if re.search(r"interview|\bcall\b|meet|schedule|available (for|to)", text, re.I):
        return "interview_request"
    if re.search(r"budget|price|\brate\b|discount|cheaper|\$\d", text, re.I):
        return "negotiation"
    return "question" if "?" in text else "other"


def draft_reply(job: dict, messages: list[dict], slots: list[str]) -> tuple[str, str, int]:
    intent = classify(messages[-1]["text"])
    if intent == "scam_signal":
        return intent, ("Thank you for your message. I keep all contact and payment on the "
                        "platform, and I cannot take on unpaid work."), 0
    history = strip_unsafe(json.dumps([m["text"] for m in messages]))
    out = llm.complete_json("client_liaison", prompt("client_liaison"),
                            f"JOB: {job.get('title')}\n{wrap(history)}\nFREE SLOTS: {slots}")
    if out and out[0].get("reply"):
        clean, _ = enforce(out[0]["reply"], min_words=3)
        if clean:
            return intent, clean, out[1]
    fallback = {
        "interview_request": "Thank you. I am free at " + ", ".join(slots[:3]) +
                             ". Please pick the time that suits you and we can meet here.",
        "negotiation": "Thank you for raising the budget. I can adjust the scope to fit it. "
                       "Which deliverable matters most to you?",
        "question": "Thank you for the question. I can write a short plan for your case on the "
                    "platform, based on the work shown in my proposal.",
        "other": "Thank you for your message. Let me know the next step you would like.",
    }
    return intent, fallback[intent], 0
