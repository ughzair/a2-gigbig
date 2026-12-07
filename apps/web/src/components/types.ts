export type Evidence = { id: string; title: string; type: string; text: string; source: string };
export type JobData = {
  job: { job_id: string; title: string; description: string; budget: number; connects_cost: number; industry: string };
  job_spec?: { requirements: string[]; required_skills: string[]; deliverables: string[] };
  risk_report?: { score: number; flags: string[]; explanation: string; injection_detected: boolean };
  fit_report?: {
    score: number; reasons: string; missing_skills: string[];
    matrix: { requirement: string; skills: string[]; evidence_ids: string[] }[];
  };
  decision?: { action: string; reasons: string[] };
  price_quote?: { amount: number; low: number; high: number; connects: number; rationale: string };
  draft?: { cover_letter: string; screening_answers: string[]; claims: { text: string; status: string }[] };
  evidence?: Evidence[];
  critique?: { approve: boolean; reasons: string[] };
  compliance?: { allowed: boolean; removed: string[]; reasons: string[] };
  preview?: { would_send: Record<string, unknown>; connects_cost: number };
  outcome?: { proposal_id: string };
  unsupported_before?: number;
  trace_id?: string;
  error?: string;
};
