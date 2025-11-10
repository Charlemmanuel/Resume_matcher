// src/api.ts — appels via le proxy /api (même origine)
export const API_URL = ""; // plus d'IP ici

export type Label = "RED" | "ORANGE" | "GREEN";
export type Breakdown = { must: number; skills: number; exp: number; lang_loc: number; edu: number; };
export type MatchResult = {
  score: number; label: Label; breakdown: Breakdown;
  must_haves?: string[]; must_haves_missing?: string[];
  skills_found_in_cv?: string[]; skills_in_job?: string[];
  missing_skills?: string[]; semantic_similarity?: number;
  exp_required_years?: number; exp_in_cv_years?: number;
  ats_flags?: string[]; suggestions?: string[];
  job_language?: string | null; cv_languages?: string[];
  job_location?: string | null; cv_location?: string | null;
};

export async function parseCv(file: File): Promise<{ text: string; chars: number }> {
  const fd = new FormData(); fd.append("file", file);
  const r = await fetch(`/api/parse_cv`, { method: "POST", body: fd });
  if (!r.ok) { const t = await r.text(); throw new Error(`HTTP ${r.status} → ${t}`); }
  const data = (await r.json()) as { text?: string; chars?: number };
  return { text: data.text || "", chars: data.chars ?? (data.text?.length ?? 0) };
}

export async function match(cv_text: string, job_text: string, weights?: Record<string, number>) {
  const r = await fetch(`/api/match`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ cv_text, job_text, weights }),
  });
  if (!r.ok) { const t = await r.text(); throw new Error(`HTTP ${r.status} → ${t}`); }
  return (await r.json()) as MatchResult;
}

// draft helpers (inchangés)
export function loadDraft(): { cv: string; job: string } {
  return { cv: localStorage.getItem("cv_text") || "", job: localStorage.getItem("job_text") || "" };
}
export function saveDraft(cv: string, job: string) { localStorage.setItem("cv_text", cv); localStorage.setItem("job_text", job); }
export function clearDraft() { localStorage.removeItem("cv_text"); localStorage.removeItem("job_text"); }
