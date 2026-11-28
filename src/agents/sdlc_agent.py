"""Agent 2: evaluate the complete SRS with deterministic ranking and RAG profiles."""
import json
from ..llm_client import LLMClient
from ..privacy_guard import PrivacyGuard
from ..retrieval import KnowledgeBase
from ..schemas import SDLCFactors, SDLCRecommendation
from ..sdlc_rules import score_sdlc_options

FACTOR_PROMPT = """Extract project characteristics from this complete IEEE 830 SRS. Do not treat TBD as fact. Output JSON: requirement_stability (stable/moderate/volatile), regulatory_criticality (low/moderate/high), complexity (low/moderate/high), frequency_of_change (low/moderate/high), safety_critical (boolean), notes (cite SRS identifiers/sections). Safety-critical is true only if the described system itself controls safety functions or failure could physically harm people."""

class SDLCAgent:
    def __init__(self, llm_client=None, knowledge_base=None):
        self.llm = llm_client or LLMClient(); self.kb = knowledge_base
        self.privacy_guard = PrivacyGuard()

    def run(self, srs: dict) -> dict:
        # The serialized complete SRS, including interface and uncertainty sections, is Agent 2's direct input.
        safe_srs, structured_privacy = self.privacy_guard.redact_structure(srs)
        srs_text = json.dumps(safe_srs, ensure_ascii=False, indent=2) if isinstance(safe_srs, dict) else str(safe_srs)
        try:
            raw_factors = self.llm.complete(FACTOR_PROMPT, srs_text)
            llm_privacy = getattr(self.llm, "last_privacy_report", {})
            f = json.loads(raw_factors)
        except (json.JSONDecodeError, TypeError):
            llm_privacy = getattr(self.llm, "last_privacy_report", {})
            f = {}
        f, factor_output_privacy = self.privacy_guard.redact_structure(f)
        factors = SDLCFactors(
            requirement_stability=f.get("requirement_stability", "moderate"),
            regulatory_criticality=f.get("regulatory_criticality", "moderate"),
            complexity=f.get("complexity", "moderate"),
            frequency_of_change=f.get("frequency_of_change", "moderate"),
            safety_critical=bool(f.get("safety_critical", False)), notes=f.get("notes", ""))
        ranked = score_sdlc_options(factors)
        evidence = self.kb.retrieve(srs_text, top_k=6, doc_type="sdlc_profiles", min_score=-1.0) if self.kb else []
        profiles = {d["title"]: d for d in evidence}
        top = ranked[0].name if ranked else "Incremental/Iterative"
        profile = profiles.get(top)
        if profile is None and profiles:
            profile = next(iter(profiles.values()))
        if profile is None:
            profile = {"phases": [], "advantages": [], "disadvantages": [], "text": "No matching profile retrieved."}
        reasons = [f"The deterministic rules rank {o.name} at {o.confidence}% fit." for o in ranked]
        if factors.notes: reasons.append(f"SRS-based factor assessment: {factors.notes}")
        reasons.append(f"Profile evidence: {profile.get('text', '')}")
        alternatives = [{"name": o.name, "fit_percent": o.confidence, "why_lower": f"Ranked below {top} by the deterministic factor rules."} for o in ranked[1:]]
        missing = list(safe_srs.get("missing_information", [])) if isinstance(safe_srs, dict) else []
        for key, label in [("constraints", "hardware, regulatory, budget and schedule constraints"), ("external_interfaces", "interface protocols and integration ownership"), ("user_roles", "stakeholder availability and decision authority")]:
            value = safe_srs.get(key) if isinstance(safe_srs, dict) else None
            if not value or value == [] or value == {}: missing.append(f"Confirm {label}.")
        recommendation = SDLCRecommendation(factors=factors, ranked_options=ranked,
            justification=" ".join(reasons), phases=[{"phase": p, "activities": "Tailored to the SRS; validate scope and acceptance criteria with stakeholders.", "deliverable": "Approved phase output", "gate": "Stakeholder review"} for p in profile.get("phases", [])],
            advantages=profile.get("advantages", []), disadvantages=[{"risk": x, "mitigation": "Track as a project risk and define a proportionate control."} for x in profile.get("disadvantages", [])],
            alternatives=alternatives, missing_information=list(dict.fromkeys(missing)), grounding_evidence=[d["id"] for d in evidence])
        privacy_report = self.privacy_guard.merge_reports(structured_privacy, llm_privacy, factor_output_privacy)
        return {"recommendation": recommendation, "evidence_used": evidence, "privacy_report": privacy_report}
