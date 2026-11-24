"""
Stakeholder Interaction Agent (step 7): conducts an adaptive interview
across multiple stakeholder roles instead of taking a single fixed
scenario paragraph as input. Each role has its own starter questions;
if an answer looks vague or incomplete, one follow-up question is asked
before moving on, rather than accepting the first answer as final.

The combined transcript across all roles becomes the "scenario" text handed
to the Requirement Identification agent - richer, multi-perspective input
instead of one paragraph written by a single author.

Mock-mode limitation, stated plainly: the offline mock always judges every
answer as "sufficient", so follow-up questions only actually fire when
LLM_PROVIDER=anthropic is used with a real API key. This mirrors the same
honest limitation already documented for other agents' offline fixtures.
"""
import json

from ..llm_client import LLMClient

SYSTEM_PROMPT = """You are a Stakeholder Interaction agent, part of an agentic AI \
system for automated software requirement gathering in the manufacturing sector.

You will be given one interview question and the stakeholder's answer to it. \
Decide whether the answer is specific enough to act on, or whether it is vague, \
incomplete, or would benefit from one clarifying follow-up question.

Respond with ONLY valid JSON, no extra commentary, in exactly this shape:
{
  "sufficient": true,
  "follow_up_question": ""
}

If the answer is vague or incomplete, set "sufficient" to false and write ONE \
specific, concrete follow-up question in "follow_up_question". If the answer is \
already specific enough, set "sufficient" to true and leave "follow_up_question" empty.
"""

ROLE_QUESTIONS = {
    "Warehouse Worker": [
        "What inventory-related tasks take the most time or cause the most problems day-to-day?",
        "What information do you currently track manually that could be automated?",
        "How is stock currently updated when items come in or go out?",
    ],
    "Production Planner": [
        "How do you currently decide which machine runs which job, and when?",
        "What causes production schedule changes most often?",
        "How do you find out whether required raw material is available before scheduling a run?",
    ],
    "Software Architect/Developer": [
        "What existing systems would this need to integrate with (ERP, MES, machine controllers, etc.)?",
        "What are the biggest technical risks or constraints for building this?",
        "Does this need real-time updates, or would periodic syncing be acceptable?",
    ],
    "Quality/Compliance Officer": [
        "What quality or regulatory standards apply to inventory and production records?",
        "What audit or record-retention requirements exist for stock and schedule data?",
        "Are there specific data security or access-control requirements for this system?",
    ],
}

_AUTO_ANSWERS = {
    "Warehouse Worker": [
        "Manually counting stock and writing it down takes forever, and we sometimes lose track of what came in versus what went out.",
        "We write item counts on paper and update a spreadsheet later, which causes delays and mistakes.",
        "Someone manually counts items and updates a shared spreadsheet at the end of the shift.",
    ],
    "Production Planner": [
        "We use a whiteboard and experience to decide which machine runs which job.",
        "Machine breakdowns and missing raw material are the most common reasons we have to change the schedule.",
        "We call the warehouse team to check if material is available before confirming a schedule.",
    ],
    "Software Architect/Developer": [
        "This would need to integrate with our existing ERP system and possibly the machine controllers on the floor.",
        "The biggest risk is keeping inventory and schedule data in sync in real time without slowing down the shop floor.",
        "Near real-time updates would be ideal, but a short delay of a few seconds should be acceptable.",
    ],
    "Quality/Compliance Officer": [
        "ISO 9001 applies to our production records, and we need traceable records of stock movements.",
        "Inspection and stock records need to be retained for audits, typically for a few years.",
        "Only authorised staff should be able to edit inventory and schedule records, and we need an audit trail of changes.",
    ],
}


class StakeholderInteractionAgent:
    def __init__(self, llm_client: LLMClient | None = None):
        self.llm = llm_client or LLMClient()

    def run(self, interactive: bool = True) -> str:
        sections = [self._interview_role(role, questions, interactive) for role, questions in ROLE_QUESTIONS.items()]
        return "\n\n".join(sections)

    def _interview_role(self, role: str, questions: list[str], interactive: bool) -> str:
        lines = [f"=== {role} ==="]

        if not interactive:
            for q, a in zip(questions, _AUTO_ANSWERS[role]):
                lines.append(f"Q: {q}\nA: {a}")
            return "\n".join(lines)

        print(f"\n--- Interview: {role} ---")
        for q in questions:
            print(f"Q: {q}")
            answer = input("A: ").strip()
            lines.append(f"Q: {q}\nA: {answer}")

            sufficient, follow_up = self._assess(q, answer)
            if not sufficient and follow_up:
                print(f"Q (follow-up): {follow_up}")
                follow_up_answer = input("A: ").strip()
                lines.append(f"Q (follow-up): {follow_up}\nA: {follow_up_answer}")
        return "\n".join(lines)

    def _assess(self, question: str, answer: str) -> tuple[bool, str]:
        raw = self.llm.complete(SYSTEM_PROMPT, f"Question: {question}\nAnswer: {answer}")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            cleaned = raw.strip().strip("`")
            if cleaned.lower().startswith("json"):
                cleaned = cleaned[4:].strip()
            data = json.loads(cleaned)
        return bool(data.get("sufficient", True)), data.get("follow_up_question", "")
