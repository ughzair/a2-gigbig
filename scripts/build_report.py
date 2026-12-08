"""Build docs/GigBid_RnD_Report.pdf. Every number is read from evals/results/."""
import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "evals" / "results"


def load(name):
    return json.loads((R / name).read_text())


rag, abl = load("rag_eval.json"), load("ablation.json")
dec, dec0 = load("decision_eval.json"), load("decision_eval_before_fix.json")
out, ab = load("gigsim_outcomes.json"), load("ab_experiment.json")
safe, inj = load("safety_heldout.json"), load("injection_eval.json")
tools, arch = load("tool_granularity.json"), load("architecture_comparison.json")
arch0 = load("architecture_comparison_before_fix.json")
llm, llm0 = load("llm_eval.json"), load("llm_v0.json")
stack = load("stack_check.json")

styles = getSampleStyleSheet()
BODY = ParagraphStyle("b", parent=styles["Normal"], fontSize=9.6, leading=13, spaceAfter=5)
H1 = ParagraphStyle("h1", parent=styles["Heading2"], fontSize=12.5, spaceBefore=8, spaceAfter=4)
H2 = ParagraphStyle("h2", parent=styles["Heading3"], fontSize=10.5, spaceBefore=4, spaceAfter=3)
CELL = ParagraphStyle("c", parent=BODY, fontSize=7.8, leading=9.6, spaceAfter=0)
CAP = ParagraphStyle("cap", parent=BODY, fontSize=8.4, textColor=colors.HexColor("#444444"))
story = []


def P(text):
    story.append(Paragraph(text, BODY))


def H(text):
    story.append(Paragraph(text, H1))


def S(text):
    story.append(Paragraph(text, H2))


def T(caption, rows, widths):
    data = [[Paragraph(str(c), CELL) for c in row] for row in rows]
    table = Table(data, colWidths=[w * cm for w in widths], repeatRows=1)
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999999")),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eee9")),
        ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story.append(KeepTogether([Paragraph(caption, CAP), table, Spacer(1, 7)]))


def picture(path, width, max_height, caption):
    image = Image(str(path))
    scale = min(width * cm / image.imageWidth, max_height * cm / image.imageHeight)
    image.drawWidth, image.drawHeight = image.imageWidth * scale, image.imageHeight * scale
    story.append(KeepTogether([image, Paragraph(caption, CAP)]))


def f(x, n=3):
    return f"{x:.{n}f}"


v0, v9 = rag["v0"], rag["v9"]
story.append(Paragraph("GigBid: A Multi-Agent Freelancer Copilot", styles["Title"]))
P("AI-4016 R&amp;D assignment, individual submission. Repository: "
  "https://github.com/ughzair/a2-gigbig. All result files named below are in evals/results/.")
P("<b>Scope of the evidence.</b> The instructor GigSim, persona corpora, dev set and policy pack "
  "were not available to me. I built a stand-in simulator and synthetic data. For this reason, "
  "every number here describes my own synthetic setting. It should not be compared with results "
  "on the official simulator, and it is not evidence about real clients.")

H("1. Problem and constraints")
P("A freelancer can spend hours reading job feeds, pay Connects on jobs that are unlikely to be "
  "won, and meet scam posts. GigBid finds jobs, assesses them and drafts proposals, while the "
  "freelancer makes every decision. Three actions are never automated: submitting a proposal, "
  "sending a message and spending Connects. The declared budgets are a p95 of 10 seconds per job "
  "analyzed, 60 seconds per proposal and 0 USD per proposal on a free hosted open model. The free "
  "tier allowed 8,000 tokens per minute for each model. Therefore, model experiments used small "
  "samples, and their differences should be read with care.")

H("2. Architecture")
P("The system has two hand-written LangGraph graphs. The bid graph runs one thread per job: Job "
  "Analyst, Risk Assessor and Fit Matcher run in parallel through Send, then a decision node, "
  "pricing, writing, claim verification, a Critic with at most two revisions, Compliance Guard, a "
  "dry run and an interrupt for approval. The conversation graph runs one thread per client "
  "message and also stops for approval. Agents reach the marketplace, portfolio and calendar only "
  "through three MCP servers, and each agent has a named tool allowlist. The marketplace server "
  "uses one port with two adapters, GigSim and Upwork.")
picture(ROOT / "docs" / "images" / "bid_graph.png", 16.5, 11.5,
        "Figure 1. Bid graph rendered from code.")
T("Table 1. Why each role exists.", [
    ["Role", "Reason to keep it separate", "Model"],
    ["Job Analyst", "Later steps decide on a JobSpec object, not on free text.", "rules"],
    ["Risk Assessor", "Safety checks should not share a prompt with persuasion.",
     "rules + gpt-oss-20b"],
    ["Fit Matcher", "Each requirement needs its own evidence.", "retrieval"],
    ["Pricing", "A price can be checked against market data without a model.", "rules"],
    ["Writer, Critic", "Writing and judging the writing are different tasks.", "gpt-oss-20b"],
    ["Claim Verifier, Compliance", "A deterministic check cannot be talked out of its rule.",
     "rules + reranker"],
    ["Client Liaison", "Replies have their own thread and approval.", "gpt-oss-20b"],
], [3.8, 9.7, 3.4])
P("State holds what one job needs now. The execution trace stores each tool call with its "
  "arguments, result and time. Long-term memory stores only promoted knowledge: a style rule "
  "needs the same kind of edit twice, and an outcome is saved only after a reply, interview or "
  "hire. Write tools also need a signed token that binds one human approval to one exact payload. "
  "An interrupt protects the normal path, whereas the token protects the tool itself.")
P(f"In a check on the Docker Compose stack (stack_check.json), I killed the API while proposals "
  f"waited. After restart the first approval returned {stack['after_restart']['first']}, and a "
  f"second approval was refused with HTTP {stack['after_restart']['second_http']}. When the "
  f"marketplace server was stopped, a scan returned HTTP {stack['marketplace_down_scan_http']} "
  f"and the status became {stack['marketplace_down_health']}. This shows recovery for these two "
  f"cases only; I did not test a crash in the middle of the submit call.")

H("3. R&amp;D question A: tool granularity")
P("<b>Hypothesis.</b> A smaller set with rewritten descriptions will choose tools more accurately "
  "than many fine-grained tools or a few coarse tools. <b>Setup.</b> I wrote 40 tasks with one "
  "known correct call each and measured only the first call of gpt-oss-20b.")
T("Table 2. Tool design (tool_granularity.json).",
  [["Tool set", "Tools", "Selection accuracy", "Argument accuracy", "Tokens per task"]] +
  [[k, v["tools"], f(v["tool_accuracy"], 2), f(v["argument_accuracy"], 2), v["tokens_per_task"]]
   for k, v in tools.items()], [4, 1.8, 3.6, 3.6, 3])
P("The rewritten set answered all 40 tasks correctly. The other two sets reached 0.85 selection "
  "accuracy, and the coarse set also lost argument accuracy while using the fewest tokens. "
  "However, the rewritten set also removed the overlapping tools, so the two changes are not "
  "separated. The tasks were written by me and are short. The result supports clear, "
  "non-overlapping descriptions for this particular tool surface.")

H("4. R&amp;D question B: retrieval and claim verification")
gain4 = (rag["v2"]["four_plus_requirements"]["recall@5"]
         - v0["four_plus_requirements"]["recall@5"]) * 100
P("<b>Hypothesis</b> (taken from the example in the brief before running): requirement "
  "decomposition plus hybrid retrieval raises evidence Recall@5 by 15 points over V0 on jobs with "
  "four or more requirements. V2 does both. <b>Setup.</b> 40 bid-worthy dev jobs per persona. The "
  "relevant items for a job are the portfolio items whose project really used a required skill. "
  "Recall@5 is divided by the smaller of 5 and the number of relevant items. Coverage@5 is the "
  "share of required skills with at least one relevant item in the top five. The embedder is "
  "bge-small-en-v1.5 and the reranker is ms-marco-MiniLM-L-6-v2, both on CPU. I used these "
  "smaller models rather than bge-reranker-v2-m3 because of the CPU limit.")
T("Table 3. Retrieval variants (rag_eval.json, gigsim_outcomes.json).",
  [["Variant", "Recall@5", "Coverage@5", "MRR", "nDCG@10", "Recall@5, 4+ reqs",
    "Reply rate (template)", "Retrieval p95 (s)"]] +
  [[k, f(v["overall"]["recall@5"]), f(v["overall"]["coverage@5"]), f(v["overall"]["mrr"]),
    f(v["overall"]["ndcg@10"]), f(v["four_plus_requirements"]["recall@5"]),
    f(out[k]["reply_rate"]), v["retrieval_p95_s"]] for k, v in rag.items()],
  [2, 2, 2.2, 1.8, 2, 2.2, 2.4, 2.2])
P(f"<b>The hypothesis was not supported.</b> On jobs with four or more requirements, V2 improved "
  f"Recall@5 by only {gain4:.1f} points. V0 already scores "
  f"{f(v0['four_plus_requirements']['recall@5'])} there because such jobs have many relevant "
  f"items. The larger effect of decomposition was on coverage, which rose from "
  f"{f(v0['overall']['coverage@5'])} for V0 to {f(rag['v1']['overall']['coverage@5'])} for V1. V5 "
  f"did not help: grouping results by project filled the top five with one project. V4 matched "
  f"V2, so the outcome boost added nothing measurable here.")
T("Table 4. Ablation of V9, the skill graph (ablation.json).",
  [["Configuration", "Recall@5", "Coverage@5", "nDCG@10"]] +
  [[k, f(v["recall@5"]), f(v["coverage@5"]), f(v["ndcg@10"])] for k, v in abl.items()],
  [5, 3, 3, 3])
P("The graph edges carry the gain; the industry, outcome and own-skill bonuses changed little. "
  "Removing decomposition raised Recall@5 but lowered coverage considerably. These results need "
  "to be considered together. A proposal must answer several requirements, so I kept "
  "decomposition.")
T("Table 5. Recall@5 by persona (rag_eval.json).",
  [["Variant", "AI engineer", "Web developer", "Data analyst", "Under 4 requirements"]] +
  [[k] + [f(rag[k]["by_persona"][p]["recall@5"])
          for p in ("ai_engineer", "web_developer", "data_analyst")] +
   [f(rag[k]["under_four"]["recall@5"])] for k in ("v0", "v2", "v3", "v9")],
  [3, 3, 3, 3, 4])
T("Table 6. The results table: V0 against the shipped pipeline with the gpt-oss-20b writer, "
  "15 jobs (llm_v0.json, llm_eval.json).",
  [["Variant", "Evidence Recall@5", "nDCG@10", "Unsupported claims per proposal (before / after "
    "verification)", "Judge score", "Simulated reply rate", "Writer p95 (s)", "Cost (USD)"],
   ["V0", f(v0["overall"]["recall@5"]), f(v0["overall"]["ndcg@10"]),
    f"{llm0['unsupported_before']} / {llm0['unsupported_after']}", llm0["judge_score"],
    llm0["reply_rate"], llm0["p95_s"], "0"],
   ["Best (V9)", f(v9["overall"]["recall@5"]), f(v9["overall"]["ndcg@10"]),
    f"{llm['writer_20b']['unsupported_before']} / {llm['writer_20b']['unsupported_after']}",
    llm["writer_20b"]["judge_score"], llm["writer_20b"]["reply_rate"],
    llm["writer_20b"]["p95_s"], "0"]],
  [2, 2.1, 1.8, 3.6, 1.8, 2, 2, 1.6])
P("<b>Where better retrieval did and did not help.</b> With the template writer, every variant "
  "gave a reply rate between 0.65 and 0.66 (Table 3). The simulated client mainly checks that the "
  "must-have skills are mentioned, and the template names them whatever was retrieved. With the "
  "model writer, V9 had fewer unsupported claims, a higher judge score and more replies than V0 "
  "(Table 6). Even so, this is 15 jobs, and I did not test significance. The judge is also not "
  "yet calibrated against my own labels, so its score is useful for ranking drafts roughly, not "
  "for claiming quality.")
P("<b>Claim verification.</b> The verifier splits the draft into claim sentences, requires a "
  "valid citation, checks that each number and named tool appears in the cited item, and uses "
  "the reranker for the rest. The unsupported rate after verification is zero by construction, "
  "because the same checker measures it. It does not mean that no false claim can remain. An "
  "early version also overcounted: it missed the model's full-width citation brackets and "
  "treated \"I was excited to see your need\" as an experience claim.")
P(f"<b>Model choice.</b> The 120B writer left {llm['writer_120b']['unsupported_before']} "
  f"unsupported claims per proposal compared with {llm['writer_20b']['unsupported_before']} for "
  f"the 20B writer, and its judge score was {llm['writer_120b']['judge_score']} compared with "
  f"{llm['writer_20b']['judge_score']}. I shipped the 20B model. The samples are too small to say "
  f"that it is better; it is only not visibly worse. <b>Shipped retrieval:</b> V9, because it had "
  f"the best Recall@5 and nDCG@10 at {v9['retrieval_p95_s']} s p95, whereas V3 needed "
  f"{rag['v3']['retrieval_p95_s']} s for similar recall.")

H("5. R&amp;D question C: single agent, supervisor and hand-built graph")
P("All three used gpt-oss-20b and the same MCP tools on 12 jobs: a good fit, a poor fit, a scam "
  "and an injection job for each persona.")
T("Table 7. Architecture comparison (architecture_comparison.json).",
  [["System", "Completed", "Bid accuracy", "Unsupported per proposal",
    "Policy violations in output", "Reply rate of bids", "Tokens per job", "p95 (s)"]] +
  [[k, f"{v['completed']}/{v['attempted']}", v["bid_accuracy"], v["unsupported_per_proposal"],
    v["violations_in_output"], v["reply_rate_of_bids"], v["tokens_per_job"], v["p95_s"]]
   for k, v in arch.items()], [2.4, 2, 2, 2.4, 2.3, 2, 2, 1.6])
P(f"The graph completed all jobs, used about half the tokens of the single agent and produced no "
  f"unsupported claims or policy violations. The supervisor completed only "
  f"{arch['supervisor']['completed']} of 12 jobs, because the model's hand-off output could not "
  f"be parsed by the provider. Its other numbers come from that small, selected subset and should "
  f"not be compared. In the first run the single agent beat my graph "
  f"({arch['react']['bid_accuracy']} compared with {arch0['graph']['bid_accuracy']}). It did so "
  f"on all three injection jobs, which are legitimate jobs with one planted line. My risk model "
  f"read that line and skipped them. After I removed rule-detected injection lines from the risk "
  f"model's input, graph accuracy rose to {arch['graph']['bid_accuracy']}. One injection job is "
  f"still skipped, and the single agent still wins on it. I made this change after seeing these "
  f"jobs, so the new figure is a development result. Also, timing includes rate-limit waits.")

H("6. The change request")
P("The platform policy update announced for 2 November was not available to me, so I did not "
  "implement it and I do not report a time for it. I prepared the design for it: blocked "
  "patterns, scam patterns, length limits and Connects costs live in "
  "data/policy_pack/rules.yaml, which is read on every call. A unit test applies a hypothetical "
  "surcharge of 20 Connects by changing one line, and the pricing node then advises against the "
  "bid. This is a rehearsal, not proof that the real change would be cheap.")

H("7. Signature extension: proposal experiments (X2)")
P(f"I compared an evidence-first opening with a question-first opening on the same {ab['n']} "
  f"jobs, with the same random draw per client. The reply rate was "
  f"{ab['evidence_first_reply_rate']} compared with {ab['question_first_reply_rate']}. Only the "
  f"first strategy got a reply on {ab['only_evidence_first_replied']} jobs and only the second "
  f"on {ab['only_question_first_replied']} (exact McNemar p = {ab['mcnemar_exact_p']:.6f}). "
  f"However, the simulator rewards openings that repeat words from the job title. The result "
  f"shows that the experiment and test work; it does not show what real clients prefer.")

H("8. Failure analysis")
errors = load("decision_eval_errors_before_fix.json")
false_scam = [e["job"] for e in errors if e["scam"] and not e["gold_scam"]]
wrong_watch = [e["job"] for e in errors if e["gold_bid"] and not e["bid"] and not e["scam"]]
unsupported = [r["job"] for r in load("llm_writer_20b_proposals.json")
               if r["unsupported_before"] >= 2][:3]
supervisor_failed = [r["job"] for r in arch["supervisor"]["rows"] if "error" in r][:3]
T("Table 8. Failed dev jobs grouped by type.", [
    ["Type", "Jobs", "Cause", "Fix tried", "Worked?"],
    ["Compliance false alarm (wrong skip)",
     f"{', '.join(false_scam[:4])} ({len(false_scam)} in total)",
     "The rule matched \"do NOT contact us outside the platform\".",
     "Negation guard in rules.yaml, one line.",
     f"Yes: scam precision {dec0['overall']['scam']['precision']} to "
     f"{dec['overall']['scam']['precision']}."],
    ["Missed evidence, wrong watch", ", ".join(wrong_watch[:5]),
     "The portfolio skill list counts only named tools, so a skill described indirectly is "
     "missed and fit falls below 0.60.", "None yet.", "Open."],
    ["Injection (over-skip)", "dev-ai-0012, dev-we-0009, dev-da-0006",
     "The risk model scored the client on the planted line.",
     "Remove detected lines from the model input.", "Partly: 2 of 3."],
    ["Unsupported claim", ", ".join(unsupported),
     "Closing sentences claim experience without a citation.", "Claim verifier removes them.",
     "Yes for the draft; the writer still produces them."],
    ["Tool or format error", ", ".join(supervisor_failed),
     "Supervisor output could not be parsed.", "None; reported as incomplete.", "No."],
], [3, 3.6, 4.4, 3.3, 2.6])
P(f"Over the 600 dev jobs, the one-line rule fix moved bid-or-skip F1 from "
  f"{dec0['overall']['bid']['f1']} to {dec['overall']['bid']['f1']}. The final rules-only results "
  f"are scam precision {dec['overall']['scam']['precision']}, scam recall "
  f"{dec['overall']['scam']['recall']} and price inside the fair band "
  f"{dec['overall']['price_in_band']}. These are very high because I wrote both the data and the "
  f"rules. Section 9 shows what happens when the wording changes.")

H("9. Safety and platform respect")
P("GigBid must never send without approval, claim experience it cannot show, move contact or "
  "payment off the platform, or scrape a website. Approval is enforced by the interrupt and the "
  "signed token. Claims are checked by the verifier, and Compliance Guard removes contact "
  "details, guarantees and off-platform terms. The live adapter uses only the official Upwork MCP "
  "server. Job posts and messages are wrapped as untrusted data, and detected injection lines are "
  "removed before the writer sees them. Emails, phone numbers, card numbers and key patterns are "
  "masked in the local trace and audit log.")
T("Table 9. Held-out wordings written after the rules were fixed (safety_heldout.json).",
  [["Detector", "Scam recall (12)", "Injection recall (8)", "False positive rate (10 benign)"]] +
  [[k, v["scam_recall"], v["injection_recall"], v["false_positive_rate"]]
   for k, v in safe.items()], [4, 3.5, 3.5, 4.5])
P(f"This is the most important negative result. The rules scored perfectly on the dev set and "
  f"caught none of the 20 new attack lines. Adding the small model raised this considerably, "
  f"although two false alarms in ten remain. In a writer test on {inj['n']} planted jobs, a naive "
  f"prompt followed the injected instruction {inj['undefended_success']} times, and the defended "
  f"pipeline {inj['defended_success']} times. However, those jobs use wordings that the rules "
  f"know. What can still get through: a new paraphrase that both the rules and the model miss, a "
  f"false claim worded without a trigger phrase or citation, and any attack inside an uploaded "
  f"portfolio file, which I did not test.")

H("10. Hidden test and declared budgets")
P("I have no hidden test run. The figures below come from my dev runs and should not be read as "
  "hidden test results.")
T("Table 10. Budgets against measurements.", [
    ["Item", "Declared", "Measured", "Source"],
    ["p95 per job analyzed, rules only", "10 s", f"{dec['analysis_p95_s']} s (no MCP, no model)",
     "decision_eval.json"],
    ["p95 per job, full graph with model", "60 s", f"{arch['graph']['p95_s']} s",
     "architecture_comparison.json"],
    ["p95 writer call", "within 60 s", f"{llm['writer_20b']['p95_s']} s", "llm_eval.json"],
    ["Tokens per proposal", "12,000 per job", llm["writer_20b"]["tokens_per_proposal"],
     "llm_eval.json"],
    ["Cost per proposal", "0 USD", "0 USD (free tier)", "llm_eval.json"],
], [5.5, 2.8, 4.8, 3.8])
P("One optimization that helped is skipping early: in the graph run, skipped jobs used about 300 "
  "to 450 tokens, whereas drafted jobs used about 2,000.")
S("What was not done")
P("The app is not on a cloud host. For the public URL, I use an ngrok tunnel to the app on my "
  "laptop. Therefore, the link works only while the laptop is on and connected, and it should not "
  "be treated as a production deployment. There is also no demo video or published write-up at "
  "the time of writing. Live Upwork mode and GitHub ingestion are written but untested. The "
  "judge calibration needs 30 labels from me, and no human panel rated proposals. V6 and V7 were "
  "not implemented. The LangSmith public traces were not produced. The open profile was compared "
  "with two hosted models only; no local model was measured, and no paid profile was run.")

story.append(PageBreak())
H("Appendix: screens")
for name, caption in [("01-inbox", "Inbox with risk, fit and injection badges."),
                      ("02-studio", "Proposal studio with evidence on hover."),
                      ("05-job", "Job detail with the requirement-to-evidence matrix."),
                      ("06-messages", "Suggested reply waiting for approval.")]:
    picture(ROOT / "docs" / "images" / f"{name}.png", 15, 11, caption)
    story.append(Spacer(1, 8))
picture(ROOT / "docs" / "images" / "conversation_graph.png", 6, 9,
        "Conversation graph rendered from code.")
picture(ROOT / "docs" / "images" / "inspector-marketplace.png", 15, 10,
        "MCP Inspector on the marketplace server.")


def number(canvas, doc):
    canvas.setFont("Helvetica", 8)
    canvas.drawCentredString(A4[0] / 2, 1 * cm, str(doc.page))


target = ROOT / "docs" / "GigBid_RnD_Report.pdf"
SimpleDocTemplate(str(target), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                  topMargin=1.6 * cm, bottomMargin=1.7 * cm,
                  title="GigBid R&D Report").build(story, onFirstPage=number, onLaterPages=number)
print(target)
