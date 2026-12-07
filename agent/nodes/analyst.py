"""Job Analyst: JobSpec from the post. Needs no tools."""
from __future__ import annotations

import re

from agent import llm
from agent.guardrails import sentences, strip_unsafe, wrap
from agent.handoffs import JobSpec
from agent.settings import prompt
from agent.skills import skills_in

ASK = re.compile(r"experience|someone who|must|need|require|know|skill|familiar|build|using", re.I)


def analyse_text(job: dict, use_llm: bool = True) -> JobSpec:
    text = strip_unsafe(job["description"])
    base = {"job_id": job["job_id"], "title": job["title"],
            "screening_questions": job.get("screening_questions", []),
            "budget_max": job.get("budget"), "budget_min": job.get("budget")}
    if use_llm:
        out = llm.complete_json("analyst", prompt("analyst"), wrap(f"{job['title']}\n{text}"))
        if out:
            data = out[0]
            return JobSpec(**base, requirements=data.get("requirements", []),
                           required_skills=data.get("required_skills", []),
                           deliverables=data.get("deliverables", []),
                           hidden_needs=data.get("hidden_needs", []))
    requirements, skills = [], []
    parts = sentences(text)
    for sentence in parts[1:]:  # the first sentence states the project, not a requirement
        if ASK.search(sentence):
            found = skills_in(sentence)
            if found:
                requirements.append(sentence)
                skills += found
    # Tagged skills are reliable but incomplete.
    skills = list(dict.fromkeys(skills + job.get("skills_tagged", [])))
    return JobSpec(**base, requirements=requirements, required_skills=skills,
                   deliverables=parts[:1])
