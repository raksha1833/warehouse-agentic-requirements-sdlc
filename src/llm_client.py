"""
Thin wrapper around whichever LLM actually answers a prompt, so the agents
themselves don't need to know or care which provider is behind them.

Two providers are supported out of the box:
  - "anthropic": a real call to the Anthropic API (needs ANTHROPIC_API_KEY)
  - "mock":      a deterministic canned response, so the full pipeline can be
                 demoed, tested, or shown to your professor without needing
                 an API key or internet access.
"""
import json
import re

from . import config


class LLMClient:
    def __init__(self, provider: str | None = None):
        self.provider = provider or config.LLM_PROVIDER

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        if self.provider == "anthropic":
            return self._call_anthropic(system_prompt, user_prompt)
        elif self.provider == "mock":
            return self._call_mock(system_prompt, user_prompt)
        raise ValueError(f"Unknown LLM provider: {self.provider!r} (expected 'anthropic' or 'mock')")

    def _call_anthropic(self, system_prompt: str, user_prompt: str) -> str:
        import anthropic  # imported lazily so mock mode never needs this installed

        if not config.ANTHROPIC_API_KEY:
            raise RuntimeError(
                "LLM_PROVIDER is set to 'anthropic' but ANTHROPIC_API_KEY is empty. "
                "Set it in your .env file, or switch LLM_PROVIDER=mock to run offline."
            )

        client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
        response = client.messages.create(
            model=config.ANTHROPIC_MODEL,
            max_tokens=1500,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        return response.content[0].text

    def _call_mock(self, system_prompt: str, user_prompt: str) -> str:
        """
        Returns realistic canned JSON so the pipeline is runnable with zero
        setup. Which response to return is decided by a keyword check
        against the system prompt (each agent's prompt is distinct enough
        for this to work reliably).

        The Quality Check, Clarification, and Compliance mocks are dynamic:
        they parse the requirement IDs/statements out of user_prompt and
        generate a plausible response for exactly those items, rather than
        returning one fixed list. This means they correctly handle ANY
        requirement set thrown at them - the original warehouse scenario,
        the combined multi-stakeholder scenario, or anything else - instead
        of only matching the original 8-item default.
        """
        prompt_lower = system_prompt.lower()
        if "requirement identification" in prompt_lower:
            return json.dumps(self._select_requirement_mock(user_prompt))
        if "sdlc factor extraction" in prompt_lower:
            return json.dumps(_MOCK_SDLC_FACTORS)
        if "sdlc justification" in prompt_lower:
            return json.dumps(_MOCK_SDLC_JUSTIFICATION)
        if "stakeholder interaction" in prompt_lower:
            # Mock mode always judges answers as sufficient - see stakeholder_agent.py's
            # docstring for why follow-up questions only fire with a real API key.
            return json.dumps({"sufficient": True, "follow_up_question": ""})
        if "quality check agent" in prompt_lower:
            return json.dumps(_mock_quality_for(user_prompt))
        if "clarification agent" in prompt_lower:
            return json.dumps(_mock_clarification_for(user_prompt))
        if "compliance agent" in prompt_lower:
            return json.dumps(_mock_compliance_for(user_prompt))
        return json.dumps({"error": "no mock response defined for this prompt"})

    @staticmethod
    def _select_requirement_mock(user_prompt: str) -> dict:
        """Picks a canned requirement set based on keywords in the scenario text,
        so offline evaluation across several scenarios (see evaluation/) produces
        genuinely different output instead of one fixed answer regardless of input.
        Falls back to the warehouse/inventory scenario, which is the project default."""
        text = user_prompt.lower()
        if "=== warehouse worker ===" in text and "=== production planner ===" in text:
            return _MOCK_REQUIREMENTS_COMBINED
        if "production run" in text or "machine availability" in text or "material readiness" in text:
            return _MOCK_REQUIREMENTS_PRODUCTION
        if "supplier" in text or "vendor" in text or "purchase order" in text:
            return _MOCK_REQUIREMENTS_SUPPLIER
        if "inspection" in text or "defective" in text or "corrective action" in text:
            return _MOCK_REQUIREMENTS_QUALITY
        return _MOCK_REQUIREMENTS


_MOCK_REQUIREMENTS = {
    "requirements": [
        {"id": "FR-01", "statement": "System shall allow a warehouse worker to scan a barcode to update stock quantity", "category": "Functional", "subtype": "", "citation": "STD-EQUIP-01", "confidence": 88, "needs_review": False},
        {"id": "FR-02", "statement": "System shall record each stock movement (in/out) with timestamp and worker ID", "category": "Functional", "subtype": "", "citation": "STD-TRACE-01", "confidence": 93, "needs_review": False},
        {"id": "FR-03", "statement": "System shall send an alert when any item's stock falls below a defined minimum threshold", "category": "Functional", "subtype": "", "citation": "none", "confidence": 82, "needs_review": False},
        {"id": "FR-04", "statement": "System shall allow managers to set or adjust minimum stock thresholds per item", "category": "Functional", "subtype": "", "citation": "none", "confidence": 80, "needs_review": False},
        {"id": "FR-05", "statement": "System shall generate a daily stock summary report", "category": "Functional", "subtype": "", "citation": "STD-RECORDS-01", "confidence": 85, "needs_review": False},
        {"id": "NFR-01", "statement": "Stock count shall update within 2 seconds of a successful scan", "category": "Non-Functional", "subtype": "Performance", "citation": "none", "confidence": 75, "needs_review": False},
        {"id": "NFR-02", "statement": "System shall remain usable during intermittent factory-floor network connectivity", "category": "Non-Functional", "subtype": "Reliability", "citation": "none", "confidence": 70, "needs_review": False},
        {"id": "NFR-03", "statement": "Only authorised warehouse staff shall be able to modify stock records", "category": "Non-Functional", "subtype": "Security", "citation": "none", "confidence": 55, "needs_review": True},
    ]
}

_MOCK_SDLC_FACTORS = {
    "requirement_stability": "moderate",
    "regulatory_criticality": "moderate",
    "complexity": "moderate",
    "frequency_of_change": "moderate",
    "safety_critical": False,
    "notes": (
        "Several core functional requirements appear settled, while some non-functional "
        "requirements are still being refined through the quality-check and clarification "
        "steps. Record-keeping and traceability-related requirements create moderate "
        "compliance obligations without indicating a safety-critical system."
    ),
}

_MOCK_SDLC_JUSTIFICATION = {
    "justification": (
        "The moderate regulatory criticality created by record-keeping and traceability "
        "requirements, combined with non-functional requirements still under clarification, "
        "favors a hybrid approach that pairs iterative delivery with compliance checkpoints. "
        "No SDLC-selection guidance document matched closely enough to cite directly for this "
        "input, so this reasoning follows from the computed factors rather than a specific "
        "retrieved excerpt."
    ),
    "grounding_evidence": [],
}


def _mock_quality_for(user_prompt: str) -> dict:
    """Dynamically flags obviously vague terms in whatever requirements are
    given, instead of matching a fixed list of IDs. This is a simple
    heuristic standing in for real LLM judgement - it reliably catches the
    same two classic problems (undefined terms, unmeasurable "usability"
    claims) regardless of which scenario produced the requirements."""
    results = []
    for line in user_prompt.strip().split("\n"):
        if ":" not in line:
            continue
        req_id, statement = line.split(":", 1)
        req_id = req_id.strip()
        text = statement.lower()
        issues = []
        if "usable" in text or "user-friendly" in text or "user friendly" in text:
            issues += ["ambiguity", "untestable"]
        if "authorised" in text or "authorized" in text:
            issues.append("undefined_terminology")
        results.append({
            "requirement_id": req_id,
            "issues": issues,
            "status": "needs_clarification" if issues else "pass",
        })
    return {"results": results}


def _mock_clarification_for(user_prompt: str) -> dict:
    """Generates a plausible follow-up question for each flagged requirement
    it's given, based on which issue type was flagged - dynamic like
    _mock_quality_for, for the same reason."""
    questions = []
    for line in user_prompt.strip().split("\n"):
        if ":" not in line or "[issues:" not in line:
            continue
        req_id = line.split(":", 1)[0].strip()
        if "ambiguity" in line or "untestable" in line:
            questions.append({
                "requirement_id": req_id,
                "question": f"Can you give a measurable definition for the vague term in {req_id} (e.g. a concrete time limit, threshold, or condition)?",
            })
        elif "undefined_terminology" in line:
            questions.append({
                "requirement_id": req_id,
                "question": f"How exactly is the undefined term in {req_id} determined (e.g. by login credentials, a role assignment, or physical access)?",
            })
        else:
            questions.append({
                "requirement_id": req_id,
                "question": f"Can you provide more detail to resolve the flagged issue in {req_id}?",
            })
    return {"questions": questions}


def _mock_compliance_for(user_prompt: str) -> dict:
    """Builds a plausible compliance mapping per requirement from whatever
    retrieval evidence was actually handed to it (parsed out of the
    'possible match: [ID] ...' lines ComplianceAgent builds), instead of a
    fixed ID-keyed list. Works for any requirement set."""
    mappings = []
    for block in user_prompt.strip().split("\n\n"):
        lines = block.strip().split("\n")
        if not lines or ":" not in lines[0]:
            continue
        req_id = lines[0].split(":", 1)[0].strip()
        match_line = next((l for l in lines if "possible match:" in l), "")

        if "none found" in match_line or not match_line:
            mappings.append({
                "requirement_id": req_id, "applicable_standard": "none", "required_control": "none",
                "evidence": "none", "gap": "none", "approval_checkpoint_needed": False, "retention_obligation": "none",
            })
            continue

        match = re.search(r"\[([\w-]+)\]", match_line)
        std_id = match.group(1) if match else "none"
        mappings.append({
            "requirement_id": req_id,
            "applicable_standard": std_id,
            "required_control": "Follow the retrieved standard's control for this requirement",
            "evidence": "Retrieved standard excerpt appears directly relevant to this requirement",
            "gap": "Specific retention/verification detail not yet stated in the requirement",
            "approval_checkpoint_needed": True,
            "retention_obligation": "Retain related records for a defined period (duration not yet specified)",
        })
    return {"mappings": mappings}


_MOCK_REQUIREMENTS_PRODUCTION = {
    "requirements": [
        {"id": "FR-01", "statement": "System shall generate a production schedule based on incoming orders, machine availability, and material readiness", "category": "Functional", "subtype": "", "citation": "none", "confidence": 84, "needs_review": False},
        {"id": "FR-02", "statement": "System shall prevent a machine from being scheduled for two overlapping production runs", "category": "Functional", "subtype": "", "citation": "none", "confidence": 88, "needs_review": False},
        {"id": "FR-03", "statement": "System shall reschedule affected production runs when a machine becomes unavailable", "category": "Functional", "subtype": "", "citation": "none", "confidence": 80, "needs_review": False},
        {"id": "FR-04", "statement": "System shall notify shop-floor supervisors when the production schedule changes", "category": "Functional", "subtype": "", "citation": "none", "confidence": 82, "needs_review": False},
        {"id": "FR-05", "statement": "System shall check raw-material stock availability before confirming a scheduled production run", "category": "Functional", "subtype": "", "citation": "STD-TRACE-01", "confidence": 78, "needs_review": False},
        {"id": "NFR-01", "statement": "System shall generate an updated schedule within 10 seconds of a change in machine availability", "category": "Non-Functional", "subtype": "Performance", "citation": "none", "confidence": 72, "needs_review": False},
        {"id": "NFR-02", "statement": "System shall retain the last confirmed schedule if the scheduling engine fails to generate a new one", "category": "Non-Functional", "subtype": "Reliability", "citation": "none", "confidence": 70, "needs_review": False},
        {"id": "NFR-03", "statement": "Only production planners shall be able to modify the production schedule", "category": "Non-Functional", "subtype": "Security", "citation": "none", "confidence": 75, "needs_review": False},
    ]
}

_MOCK_REQUIREMENTS_SUPPLIER = {
    "requirements": [
        {"id": "FR-01", "statement": "System shall allow procurement staff to onboard a new supplier by recording required documentation such as registration and certifications", "category": "Functional", "subtype": "", "citation": "STD-SUPPLIER-01", "confidence": 90, "needs_review": False},
        {"id": "FR-02", "statement": "System shall record purchase orders issued to a supplier, including item, quantity, and expected delivery date", "category": "Functional", "subtype": "", "citation": "none", "confidence": 85, "needs_review": False},
        {"id": "FR-03", "statement": "System shall record actual delivery date and quality outcome against each purchase order", "category": "Functional", "subtype": "", "citation": "STD-SUPPLIER-01", "confidence": 84, "needs_review": False},
        {"id": "FR-04", "statement": "System shall automatically flag a supplier when delivery is late or the recorded quality outcome fails defined criteria", "category": "Functional", "subtype": "", "citation": "STD-SUPPLIER-01", "confidence": 83, "needs_review": False},
        {"id": "FR-05", "statement": "System shall generate a periodic supplier performance report summarising on-time delivery rate and quality pass rate", "category": "Functional", "subtype": "", "citation": "none", "confidence": 80, "needs_review": False},
        {"id": "NFR-01", "statement": "Only procurement staff shall be able to edit supplier records", "category": "Non-Functional", "subtype": "Security", "citation": "none", "confidence": 76, "needs_review": False},
        {"id": "NFR-02", "statement": "System shall be available during standard business hours with only planned maintenance downtime", "category": "Non-Functional", "subtype": "Availability", "citation": "none", "confidence": 68, "needs_review": False},
        {"id": "NFR-03", "statement": "Supplier records shall be retained for a defined retention period", "category": "Non-Functional", "subtype": "Reliability", "citation": "STD-RECORDS-01", "confidence": 74, "needs_review": False},
    ]
}

_MOCK_REQUIREMENTS_QUALITY = {
    "requirements": [
        {"id": "FR-01", "statement": "System shall allow a quality inspector to record inspection results for a finished-goods batch", "category": "Functional", "subtype": "", "citation": "none", "confidence": 87, "needs_review": False},
        {"id": "FR-02", "statement": "System shall automatically flag a batch as defective when inspection results fail defined acceptance criteria", "category": "Functional", "subtype": "", "citation": "STD-CORRECT-01", "confidence": 90, "needs_review": False},
        {"id": "FR-03", "statement": "System shall allow a quality officer to log the corrective action taken for a defective batch", "category": "Functional", "subtype": "", "citation": "STD-CORRECT-01", "confidence": 89, "needs_review": False},
        {"id": "FR-04", "statement": "System shall allow a defective batch to be traced back to its originating production run", "category": "Functional", "subtype": "", "citation": "STD-TRACE-01", "confidence": 91, "needs_review": False},
        {"id": "FR-05", "statement": "System shall notify the quality manager when defect trends exceed a defined threshold across recent batches", "category": "Functional", "subtype": "", "citation": "none", "confidence": 77, "needs_review": False},
        {"id": "NFR-01", "statement": "Inspection results shall be saved and reflected in the batch status within 5 seconds", "category": "Non-Functional", "subtype": "Performance", "citation": "none", "confidence": 73, "needs_review": False},
        {"id": "NFR-02", "statement": "Only quality assurance staff shall be able to edit inspection records", "category": "Non-Functional", "subtype": "Security", "citation": "none", "confidence": 78, "needs_review": False},
        {"id": "NFR-03", "statement": "Inspection records shall be retained for a defined audit period", "category": "Non-Functional", "subtype": "Reliability", "citation": "STD-RECORDS-01", "confidence": 80, "needs_review": False},
    ]
}


_MOCK_REQUIREMENTS_COMBINED = {
    "requirements": [
        {"id": "FR-01", "statement": "System shall allow a warehouse worker to scan a barcode to update stock quantity", "category": "Functional", "subtype": "", "citation": "STD-EQUIP-01", "confidence": 88, "needs_review": False},
        {"id": "FR-02", "statement": "System shall record each stock movement (in/out) with timestamp and worker ID", "category": "Functional", "subtype": "", "citation": "STD-TRACE-01", "confidence": 93, "needs_review": False},
        {"id": "FR-03", "statement": "System shall send an alert when any item's stock falls below a defined minimum threshold", "category": "Functional", "subtype": "", "citation": "none", "confidence": 82, "needs_review": False},
        {"id": "FR-04", "statement": "System shall generate a production schedule based on incoming orders, machine availability, and material readiness", "category": "Functional", "subtype": "", "citation": "none", "confidence": 84, "needs_review": False},
        {"id": "FR-05", "statement": "System shall check current warehouse stock levels before confirming a production schedule", "category": "Functional", "subtype": "", "citation": "STD-TRACE-01", "confidence": 86, "needs_review": False},
        {"id": "FR-06", "statement": "System shall prevent a machine from being scheduled for two overlapping production runs", "category": "Functional", "subtype": "", "citation": "none", "confidence": 88, "needs_review": False},
        {"id": "FR-07", "statement": "System shall reschedule affected production runs when a machine becomes unavailable", "category": "Functional", "subtype": "", "citation": "none", "confidence": 80, "needs_review": False},
        {"id": "FR-08", "statement": "System shall notify shop-floor supervisors when the production schedule changes", "category": "Functional", "subtype": "", "citation": "none", "confidence": 82, "needs_review": False},
        {"id": "NFR-01", "statement": "Stock count and schedule updates shall be reflected within 10 seconds of a change", "category": "Non-Functional", "subtype": "Performance", "citation": "none", "confidence": 74, "needs_review": False},
        {"id": "NFR-02", "statement": "System shall remain usable during intermittent factory-floor network connectivity", "category": "Non-Functional", "subtype": "Reliability", "citation": "none", "confidence": 70, "needs_review": False},
        {"id": "NFR-03", "statement": "Only authorised warehouse staff shall be able to modify stock records", "category": "Non-Functional", "subtype": "Security", "citation": "none", "confidence": 55, "needs_review": True},
        {"id": "NFR-04", "statement": "Only production planners shall be able to modify the production schedule", "category": "Non-Functional", "subtype": "Security", "citation": "none", "confidence": 75, "needs_review": False},
    ]
}
