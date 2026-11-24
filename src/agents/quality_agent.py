"""
Quality-check agent (step 10): checks each requirement for ambiguity,
incompleteness, inconsistency, duplication, infeasibility, lack of
testability, missing source, undefined terminology, conflicting stakeholder
expectations, or missing security/compliance controls.

Requirements that fail these checks get status "needs_clarification" and
are picked up by the ClarificationAgent next in the pipeline.
"""
import json

from ..llm_client import LLMClient
from ..schemas import QualityCheckResult, Requirement

SYSTEM_PROMPT = """You are a Quality Check agent, part of an agentic AI system for \
automated software requirement gathering in the manufacturing sector.

Given a list of software requirements, check EACH ONE for these issue types:
ambiguity, incompleteness, inconsistency, duplication, infeasibility, untestable, \
missing_source, undefined_terminology, conflicting_expectations, \
missing_security_or_compliance_control.

A requirement can have zero, one, or several issues. If it has zero issues, \
status is "pass". If it has one or more issues, status is "needs_clarification".

Respond with ONLY valid JSON, no extra commentary, in exactly this shape:
{
  "results": [
    {"requirement_id": "FR-01", "issues": [], "status": "pass"},
    {"requirement_id": "NFR-02", "issues": ["ambiguity", "untestable"], "status": "needs_clarification"}
  ]
}

Include one result per requirement given to you, using its exact requirement_id.
Be genuinely critical — vague terms like "usable", "fast", "secure", or "authorised" \
without a measurable definition should be flagged as ambiguity or untestable.
"""


class QualityCheckAgent:
    def __init__(self, llm_client: LLMClient | None = None):
        self.llm = llm_client or LLMClient()

    def run(self, requirements: list[Requirement]) -> list[QualityCheckResult]:
        requirements_text = "\n".join(f"{r.id}: {r.statement}" for r in requirements)
        raw = self.llm.complete(SYSTEM_PROMPT, requirements_text)
        data = self._parse(raw)
        return [QualityCheckResult(**item) for item in data["results"]]

    @staticmethod
    def _parse(raw: str) -> dict:
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            cleaned = raw.strip().strip("`")
            if cleaned.lower().startswith("json"):
                cleaned = cleaned[4:].strip()
            return json.loads(cleaned)
