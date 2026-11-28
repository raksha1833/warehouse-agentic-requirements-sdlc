"""Two-agent flow: RequirementAgent -> IEEE 830 SRS -> SDLCAgent."""
from dataclasses import asdict
from .agents.requirement_agent import RequirementAgent
from .agents.sdlc_agent import SDLCAgent
from .llm_client import LLMClient
from .privacy_guard import PrivacyGuard
from .retrieval import KnowledgeBase


class Orchestrator:
    def __init__(self, provider=None, kb_path="knowledge_base/documents.json", interactive_approval=False):
        llm = LLMClient(provider)
        kb = KnowledgeBase(kb_path)
        self.requirement_agent = RequirementAgent(llm, kb)
        self.sdlc_agent = SDLCAgent(llm, kb)

    def run(self, scenario: str) -> dict:
        first = self.requirement_agent.run(scenario)
        second = self.sdlc_agent.run(first["srs"])
        rec = second["recommendation"]
        result = {"scenario": first.get("scenario", scenario), "srs": first["srs"], "requirements": [asdict(r) for r in first["requirements"]],
                 "requirement_evidence_used": first["evidence_used"],
                 "privacy_report": PrivacyGuard.merge_reports(first.get("privacy_report", {}), second.get("privacy_report", {})),
                 "sdlc_recommendation": {"factors": asdict(rec.factors), "ranked_options": [asdict(o) for o in rec.ranked_options],
                    "justification": rec.justification, "phases": rec.phases, "advantages": rec.advantages,
                    "disadvantages": rec.disadvantages, "alternatives": rec.alternatives,
                    "missing_information": rec.missing_information, "grounding_evidence": rec.grounding_evidence},
                 "sdlc_evidence_used": second["evidence_used"]}
        result["sdlc_markdown"] = self._sdlc_markdown(result["sdlc_recommendation"])
        return result

    @staticmethod
    def _sdlc_markdown(r):
        out = ["# Development Approach Recommendation", "", "## 1. Recommended Development Approach", ""]
        out += [f"- **{x['name']}** — {x['confidence']}% fit" for x in r["ranked_options"]]
        out += ["", "## 2. Reasons / Justification", "", r["justification"], "", "## 3. SDLC Phases", ""]
        out += [f"{i}. **{p['phase']}** — {p['activities']} Deliverable: {p['deliverable']}. Gate: {p['gate']}." for i,p in enumerate(r["phases"],1)]
        out += ["", "## 4. Advantages", ""] + [f"- {x}" for x in r["advantages"]]
        out += ["", "## 5. Disadvantages / Risks", ""] + [f"- **Risk:** {x['risk']} **Mitigation:** {x['mitigation']}" for x in r["disadvantages"]]
        out += ["", "## 6. Alternatives Considered & Missing Information", ""]
        out += [f"- **{x['name']} ({x['fit_percent']}%)**: {x['why_lower']}" for x in r["alternatives"]]
        out += ["", "Missing information:"] + [f"- {x}" for x in r["missing_information"]]
        out += ["", f"Evidence: {', '.join(r['grounding_evidence']) or 'None retrieved'}"]
        return "\n".join(out)
