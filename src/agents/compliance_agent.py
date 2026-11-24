"""
Compliance agent (step 11): maps each requirement to applicable standards,
identifies the required control, supporting evidence, any compliance gap,
whether a human approval checkpoint is needed, and retention obligations.

Per step 11's rule, this agent never makes a final legal/regulatory
determination — its output is a flagged mapping for a human compliance or
quality officer to confirm, not an approved fact.
"""
import json

from ..llm_client import LLMClient
from ..retrieval import KnowledgeBase
from ..schemas import ComplianceMapping, Requirement

SYSTEM_PROMPT = """You are a Compliance agent, part of an agentic AI system for \
automated software requirement gathering in the manufacturing sector.

For each requirement, you are given the closest matching standard excerpt found \
by retrieval (or "none" if nothing matched well). Decide whether that standard \
genuinely applies, what control it implies, what evidence supports the mapping, \
whether there is a compliance gap (something the requirement doesn't yet cover \
that the standard would expect), whether a human approval checkpoint is needed, \
and any data-retention obligation implied.

You do not make final legal or regulatory determinations — flag mappings and \
gaps for a human compliance/quality officer to confirm.

Respond with ONLY valid JSON, no extra commentary, in exactly this shape:
{
  "mappings": [
    {
      "requirement_id": "FR-02",
      "applicable_standard": "STD-TRACE-01",
      "required_control": "...",
      "evidence": "...",
      "gap": "none",
      "approval_checkpoint_needed": false,
      "retention_obligation": "..."
    }
  ]
}

Use "none" for applicable_standard, gap, or retention_obligation when there is
genuinely nothing applicable — do not force a mapping that doesn't fit.
Set approval_checkpoint_needed to true whenever a gap is identified, or the
requirement touches security, safety, or regulated data handling.
"""


class ComplianceAgent:
    def __init__(self, llm_client: LLMClient | None = None, knowledge_base: KnowledgeBase | None = None):
        self.llm = llm_client or LLMClient()
        self.kb = knowledge_base

    def run(self, requirements: list[Requirement]) -> list[ComplianceMapping]:
        entries = []
        for r in requirements:
            match = self.kb.retrieve(r.statement, top_k=1, doc_type="standard") if self.kb else []
            if match:
                m = match[0]
                entries.append(f"{r.id}: {r.statement}\n  possible match: [{m['id']}] {m['title']}: {m['text']}")
            else:
                entries.append(f"{r.id}: {r.statement}\n  possible match: none found above threshold")

        raw = self.llm.complete(SYSTEM_PROMPT, "\n\n".join(entries))
        data = self._parse(raw)
        return [ComplianceMapping(**item) for item in data["mappings"]]

    @staticmethod
    def _parse(raw: str) -> dict:
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            cleaned = raw.strip().strip("`")
            if cleaned.lower().startswith("json"):
                cleaned = cleaned[4:].strip()
            return json.loads(cleaned)
