"""
Clarification agent (step 7 / step 10): for any requirement the Quality
Check agent flagged as "needs_clarification", generate specific follow-up
questions a stakeholder should answer to resolve the issue — mirroring the
adaptive-interview follow-up behaviour described in step 7, just applied
after the fact rather than live in a conversation.
"""
import json

from ..llm_client import LLMClient
from ..schemas import ClarificationQuestion, QualityCheckResult, Requirement

SYSTEM_PROMPT = """You are a Clarification agent, part of an agentic AI system for \
automated software requirement gathering in the manufacturing sector.

You will be given requirements that were flagged with quality issues (e.g. \
ambiguity, untestable, undefined_terminology). For each one, write 1-2 specific \
follow-up questions that, if answered by a stakeholder, would resolve the issue \
and make the requirement precise and testable.

Respond with ONLY valid JSON, no extra commentary, in exactly this shape:
{
  "questions": [
    {"requirement_id": "NFR-02", "question": "..."},
    {"requirement_id": "NFR-02", "question": "..."}
  ]
}

Questions must be concrete and answerable, not generic ("please clarify this
requirement" is not acceptable).
"""


class ClarificationAgent:
    def __init__(self, llm_client: LLMClient | None = None):
        self.llm = llm_client or LLMClient()

    def run(
        self, requirements: list[Requirement], quality_results: list[QualityCheckResult]
    ) -> list[ClarificationQuestion]:
        flagged_ids = {q.requirement_id for q in quality_results if q.status == "needs_clarification"}
        if not flagged_ids:
            return []

        issues_by_id = {q.requirement_id: q.issues for q in quality_results}
        flagged_text = "\n".join(
            f"{r.id}: {r.statement}  [issues: {', '.join(issues_by_id.get(r.id, []))}]"
            for r in requirements
            if r.id in flagged_ids
        )

        raw = self.llm.complete(SYSTEM_PROMPT, flagged_text)
        data = self._parse(raw)
        return [ClarificationQuestion(**item) for item in data["questions"]]

    @staticmethod
    def _parse(raw: str) -> dict:
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            cleaned = raw.strip().strip("`")
            if cleaned.lower().startswith("json"):
                cleaned = cleaned[4:].strip()
            return json.loads(cleaned)
