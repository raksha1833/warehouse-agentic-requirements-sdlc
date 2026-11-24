"""
Agent 1: Requirement Identification Agent

Evaluation task (i): "Identify and list the software requirements for a
given scenario, functionality, module, etc."

Phase 1 update: retrieval-grounded generation (step 6). Before asking the
LLM to generate requirements, relevant knowledge-base entries are retrieved
and handed to it as evidence, and the LLM is asked to cite which entry (if
any) justifies each requirement, plus a confidence score.
"""
import json

from ..llm_client import LLMClient
from ..retrieval import KnowledgeBase
from ..schemas import Requirement

SYSTEM_PROMPT = """You are a Requirement Identification agent, part of an agentic AI \
system for automated software requirement gathering in the manufacturing sector.

Given a plain-language description of a software scenario or module for a \
manufacturing business, identify a complete list of functional and \
non-functional software requirements.

You may be given relevant policy/standard excerpts as evidence, each labeled \
with a bracketed ID like [STD-TRACE-01]. When a requirement is directly \
justified by one of these excerpts, set "citation" to that ID and give it a \
high confidence (85-100). If a requirement is reasonable but not backed by \
any given excerpt, set "citation" to "none" and use a moderate confidence \
(60-84). If you are unsure a requirement is correct or complete, use a low \
confidence (below 60).

Respond with ONLY valid JSON, no extra commentary, in exactly this shape:
{
  "requirements": [
    {"id": "FR-01", "statement": "...", "category": "Functional", "subtype": "", "citation": "none", "confidence": 90, "needs_review": false},
    {"id": "NFR-01", "statement": "...", "category": "Non-Functional", "subtype": "Performance", "citation": "STD-TRACE-01", "confidence": 92, "needs_review": false}
  ]
}

Rules:
- Use FR-xx ids for functional requirements, NFR-xx ids for non-functional requirements.
- Non-functional requirements must have a subtype, e.g. Performance, Security, \
Reliability, or Usability. Functional requirements use an empty subtype "".
- Cover at minimum: the core functional behaviour, data handling, one performance \
requirement, one reliability requirement, and one security/access-control requirement.
- Each requirement statement must be specific and testable, phrased as "System shall ...".
- Set "needs_review" to true whenever confidence is below 60.
"""


class RequirementAgent:
    """Wraps an LLM call that turns a scenario description into a structured,
    evidence-grounded requirements list."""

    def __init__(self, llm_client: LLMClient | None = None, knowledge_base: KnowledgeBase | None = None):
        self.llm = llm_client or LLMClient()
        self.kb = knowledge_base

    def run(self, scenario: str) -> dict:
        evidence = self.kb.retrieve(scenario, top_k=3, doc_type="standard") if self.kb else []
        user_prompt = self._build_prompt(scenario, evidence)

        raw = self.llm.complete(SYSTEM_PROMPT, user_prompt)
        data = self._parse(raw)
        requirements = [Requirement(**item) for item in data["requirements"]]

        return {"requirements": requirements, "evidence_used": evidence}

    @staticmethod
    def _build_prompt(scenario: str, evidence: list[dict]) -> str:
        if not evidence:
            return f"Scenario:\n{scenario}"

        evidence_text = "\n\n".join(
            f"[{e['id']}] {e['title']} (source: {e['source']}, version: {e['version']}):\n{e['text']}"
            for e in evidence
        )
        return (
            f"Scenario:\n{scenario}\n\n"
            f"Relevant policy/standard excerpts (ground your requirements in these "
            f"where applicable, citing the bracketed ID):\n{evidence_text}"
        )

    @staticmethod
    def _parse(raw: str) -> dict:
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            # Some LLMs wrap JSON in ```json ... ``` fences despite instructions.
            cleaned = raw.strip().strip("`")
            if cleaned.lower().startswith("json"):
                cleaned = cleaned[4:].strip()
            return json.loads(cleaned)
