"""
Coordinator: runs the agent pipeline in sequence and packages the combined
result.

Pipeline order:
  1. RequirementAgent      - identify requirements for the scenario (grounded)
  2. QualityCheckAgent      - flag ambiguous/incomplete/untestable requirements
  3. ClarificationAgent     - generate follow-up questions for flagged ones
  4. ComplianceAgent        - map requirements to standards, gaps, obligations
  5. SDLCAgent              - recommend an SDLC model (factors + rules + justification)
  6. ApprovalManager        - human approves/rejects/modifies before anything is final

This is a minimal stand-in for the full "Coordinator agent" described in the
project's multi-agent architecture (step 4).
"""
from dataclasses import asdict

from .agents.clarification_agent import ClarificationAgent
from .agents.compliance_agent import ComplianceAgent
from .agents.quality_agent import QualityCheckAgent
from .agents.requirement_agent import RequirementAgent
from .agents.sdlc_agent import SDLCAgent
from .approval import ApprovalManager
from .llm_client import LLMClient
from .retrieval import KnowledgeBase


class Orchestrator:
    def __init__(
        self,
        provider: str | None = None,
        kb_path: str = "knowledge_base/documents.json",
        interactive_approval: bool = True,
    ):
        llm = LLMClient(provider)
        knowledge_base = KnowledgeBase(kb_path)

        self.requirement_agent = RequirementAgent(llm, knowledge_base)
        self.quality_agent = QualityCheckAgent(llm)
        self.clarification_agent = ClarificationAgent(llm)
        self.compliance_agent = ComplianceAgent(llm, knowledge_base)
        self.sdlc_agent = SDLCAgent(llm, knowledge_base)
        self.approval_manager = ApprovalManager(interactive=interactive_approval)

    def run(self, scenario: str) -> dict:
        req_result = self.requirement_agent.run(scenario)
        requirements = req_result["requirements"]

        quality_results = self.quality_agent.run(requirements)
        clarification_questions = self.clarification_agent.run(requirements, quality_results)
        compliance_mappings = self.compliance_agent.run(requirements)

        sdlc_result = self.sdlc_agent.run(requirements)
        recommendation = sdlc_result["recommendation"]

        # Human-in-the-loop gate: nothing above is final until this point.
        requirements, requirement_decisions = self.approval_manager.review_requirements(requirements)
        recommendation, sdlc_decision = self.approval_manager.review_sdlc(recommendation)

        return {
            "scenario": scenario,
            "requirements": [asdict(r) for r in requirements],
            "requirement_evidence_used": req_result["evidence_used"],
            "quality_check_results": [asdict(q) for q in quality_results],
            "clarification_questions": [asdict(c) for c in clarification_questions],
            "compliance_mappings": [asdict(c) for c in compliance_mappings],
            "sdlc_recommendation": {
                "factors": asdict(recommendation.factors),
                "ranked_options": [asdict(o) for o in recommendation.ranked_options],
                "justification": recommendation.justification,
                "grounding_evidence": recommendation.grounding_evidence,
                "approval_status": recommendation.approval_status,
                "approved_option": recommendation.approved_option,
            },
            "sdlc_evidence_used": sdlc_result["evidence_used"],
            "approval_decisions": [asdict(d) for d in requirement_decisions] + [asdict(sdlc_decision)],
        }
