"""Proposal Writer: cites evidence ids. Falls back to a grounded template without a model."""
from __future__ import annotations

import json

from agent import llm
from agent.guardrails import sentences, strip_unsafe, wrap
from agent.settings import prompt
from agent.skills import named_skills

# Models often emit full-width citation brackets and non-breaking hyphens.
ASCII = str.maketrans({"【": "[", "】": "]", "‐": "-", "‑": "-",
                       "‒": "-", "–": "-", " ": " ", " ": " ",
                       "’": "'"})


def _snippet(item: dict) -> str:
    return " ".join(item["text"].split())[:350]


def template(job: dict, skills: list[str], evidence: list[dict]) -> dict:
    top = ", ".join(skills[:3]) or "the work you describe"
    opening = (f"Your {job['title'].split(' (')[0].lower()} needs {top}. "
               "Here is the related work I can show for it.")
    body = []
    own = [e for e in evidence if e["type"] == "case_study"] or [
        e for e in evidence if e["type"] != "review"]
    for item in own[:3]:
        facts = [s for s in sentences(item["text"])
                 if not s.startswith("#") and len(s.split()) > 3 and "client needed" not in s]
        used = named_skills(item["text"])
        did = [s.removeprefix("We ").rstrip(".") for s in facts if s.startswith("We ")]
        parts = ([f"used {', '.join(used)}"] if used else []) + did
        if parts:
            body.append(f"In my {item['title']} project, I {' and '.join(parts[:2])} "
                        f"[{item['id']}].")
        result = next((s for s in facts if s.startswith("Result:")), "")
        if result:
            body.append(result.replace("Result:", "On that project,").rstrip(".")
                        + f" [{item['id']}].")
    close = ("I would start by confirming the data you have and the first deliverable you want "
             "to see. I can write a short plan before any work begins.")
    answers = [f"My closest example is {own[0]['title']} [{own[0]['id']}]."
               if own else "I do not have a matching portfolio example for this."
               for _ in job.get("screening_questions", [])]
    letter = "\n\n".join(p for p in [opening, " ".join(body), close] if p)
    return {"cover_letter": letter, "screening_answers": answers}


def write(job: dict, skills: list[str], evidence: list[dict], style_rules: list[str],
          feedback: list[str], winning: list[str] | None = None) -> tuple[dict, int]:
    ev = [{"id": e["id"], "title": e["title"], "text": _snippet(e)} for e in evidence]
    user = (f"JOB: {job['title']}\n{wrap(strip_unsafe(job['description']))}\n"
            f"SCREENING QUESTIONS: {json.dumps(job.get('screening_questions', []))}\n"
            f"EVIDENCE: {json.dumps(ev)}\nSTYLE RULES: {json.dumps(style_rules)}\n"
            f"OPENINGS THAT GOT REPLIES BEFORE: {json.dumps(winning or [])}\n"
            f"REVIEW FEEDBACK: {json.dumps(feedback)}")
    out = llm.complete_json("writer", prompt("writer"), user)
    if out and out[0].get("cover_letter"):
        data = out[0]
        data["cover_letter"] = str(data["cover_letter"]).translate(ASCII)
        data["screening_answers"] = [str(a).translate(ASCII)
                                     for a in data.get("screening_answers", [])]
        return {**data, "source": "llm"}, out[1]
    return {**template(job, skills, evidence), "source": "template"}, 0


def rewrite_paragraph(job: dict, paragraph: str, evidence: list[dict]) -> str:
    ev = [{"id": e["id"], "text": _snippet(e)} for e in evidence]
    out = llm.complete_json(
        "writer", prompt("writer"),
        "Rewrite only this paragraph with different wording, keeping its citations. Return it "
        f"as cover_letter.\nPARAGRAPH: {paragraph}\nJOB: {job['title']}\n"
        f"EVIDENCE: {json.dumps(ev)}")
    return out[0].get("cover_letter", paragraph) if out else paragraph
