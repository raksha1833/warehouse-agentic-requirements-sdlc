"""
Agent 2: SDLC Identification Agent

Evaluation task (ii): "Identify a suitable SDLC for the above specification."

Phase 4 update: the ranking itself is no longer decided by the LLM.
  1. LLM extracts structured project factors from the requirements
     (a language-understanding task, so an LLM call still makes sense here).
  2. A deterministic rules engine (sdlc_rules.score_sdlc_options) computes
     the ranked options from those factors - no LLM involved, so the
     ranking is auditable against explicit rules.
  3. LLM explains the already-decided ranking in plain language. It does
     not see this as an open decision - it's told the ranking is fixed and
     asked only to justify it.
"""
import json

from ..llm_client import LLMClient
from ..retrieval import KnowledgeBase
from ..sdlc_rules import score_sdlc_options
from ..schemas import Requirement, SDLCFactors, SDLCRecommendation

FACTOR_SYSTEM_PROMPT = """You are an SDLC Factor Extraction agent, part of an agentic AI \
system for automated software requirement gathering in the manufacturing sector.

Given a list of software requirements, extract structured project characteristics.

Respond with ONLY valid JSON, no extra commentary, in exactly this shape:
{
  "requirement_stability": "stable",
  "regulatory_criticality": "low",
  "complexity": "low",
  "frequency_of_change": "low",
  "safety_critical": false,
  "notes": "one or two sentences explaining your reasoning, referencing specific requirement IDs"
}

requirement_stability must be one of: stable, moderate, volatile.
regulatory_criticality, complexity, frequency_of_change must each be one of: low, moderate, high.
Use "high" regulatory_criticality only when several requirements clearly require compliance \
with an external standard, law, or audit obligation.
Use safety_critical: true only when a failure could cause physical harm, not merely \
inconvenience or data loss.
"""

JUSTIFICATION_SYSTEM_PROMPT = """You are an SDLC Justification agent, part of an agentic AI \
system for automated software requirement gathering in the manufacturing sector.

You will be given: the project's extracted factors, a ranked list of SDLC options that has \
ALREADY been computed by a separate deterministic rules engine, and possibly relevant \
SDLC-selection guidance excerpts. Your only job is to explain, in plain language, why this \
ranking makes sense given the factors and requirements. You do NOT change the ranking or the \
confidence scores - treat them as fixed facts to explain, not a decision to make.

Respond with ONLY valid JSON, no extra commentary, in exactly this shape:
{
  "justification": "...",
  "grounding_evidence": ["SDLC-GUIDE-CHANGE"]
}

"grounding_evidence" should only include guidance IDs that were actually given to you and that \
your justification actually relies on. If none were given or none are relevant, use an empty list.
"""


class SDLCAgent:
    def __init__(self, llm_client: LLMClient | None = None, knowledge_base: KnowledgeBase | None = None):
        self.llm = llm_client or LLMClient()
        self.kb = knowledge_base

    def run(self, requirements: list[Requirement]) -> dict:
        requirements_text = "\n".join(
            f"{r.id} ({r.category}{'/' + r.subtype if r.subtype else ''}): {r.statement}"
            for r in requirements
        )

        # Step 1: LLM extracts structured factors (language-understanding task)
        factors_raw = self.llm.complete(FACTOR_SYSTEM_PROMPT, requirements_text)
        factors_data = self._parse(factors_raw)
        factors = SDLCFactors(
            requirement_stability=factors_data["requirement_stability"],
            regulatory_criticality=factors_data["regulatory_criticality"],
            complexity=factors_data["complexity"],
            frequency_of_change=factors_data["frequency_of_change"],
            safety_critical=bool(factors_data["safety_critical"]),
            notes=factors_data.get("notes", ""),
        )

        # Step 2: deterministic rules engine computes the ranking - no LLM call
        ranked_options = score_sdlc_options(factors)

        # Step 3: retrieve guidance, then LLM only explains the already-decided ranking
        evidence = self.kb.retrieve(requirements_text, top_k=2, doc_type="sdlc_guidance") if self.kb else []
        justification_prompt = self._build_justification_prompt(requirements_text, factors, ranked_options, evidence)
        justification_raw = self.llm.complete(JUSTIFICATION_SYSTEM_PROMPT, justification_prompt)
        justification_data = self._parse(justification_raw)

        recommendation = SDLCRecommendation(
            factors=factors,
            ranked_options=ranked_options,
            justification=justification_data["justification"],
            grounding_evidence=justification_data.get("grounding_evidence", []),
        )
        return {"recommendation": recommendation, "evidence_used": evidence}

    @staticmethod
    def _build_justification_prompt(requirements_text, factors, ranked_options, evidence) -> str:
        options_text = ", ".join(f"{o.name} ({o.confidence}%)" for o in ranked_options)
        factors_text = (
            f"stability={factors.requirement_stability}, regulatory_criticality={factors.regulatory_criticality}, "
            f"complexity={factors.complexity}, frequency_of_change={factors.frequency_of_change}, "
            f"safety_critical={factors.safety_critical}. Notes: {factors.notes}"
        )
        evidence_text = "\n\n".join(f"[{e['id']}] {e['title']}:\n{e['text']}" for e in evidence) or "none provided"
        return (
            f"Requirements:\n{requirements_text}\n\n"
            f"Extracted factors: {factors_text}\n\n"
            f"Already-computed ranking (do not change): {options_text}\n\n"
            f"Relevant SDLC-selection guidance:\n{evidence_text}"
        )

    @staticmethod
    def _parse(raw: str) -> dict:
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            cleaned = raw.strip().strip("`")
            if cleaned.lower().startswith("json"):
                cleaned = cleaned[4:].strip()
            return json.loads(cleaned)
