"""
Plain dataclasses describing the shapes agents pass to each other.
Kept dependency-free (no pydantic) so the project has minimal install requirements.
"""
from dataclasses import dataclass, field


@dataclass
class Requirement:
    id: str
    statement: str
    category: str              # "Functional" or "Non-Functional"
    subtype: str = ""           # e.g. "Performance", "Security", "Reliability" (non-functional only)
    citation: str = "none"      # knowledge-base document id that justifies this requirement, or "none"
    confidence: int = 100       # 0-100, how confident the agent is in this requirement
    needs_review: bool = False  # True if confidence is low or grounding is missing/weak
    approval_status: str = "pending"  # "pending" | "approved" | "modified" | "rejected" | "auto-approved (non-interactive run)"


@dataclass
class SDLCFactors:
    requirement_stability: str    # "stable" | "moderate" | "volatile"
    regulatory_criticality: str    # "low" | "moderate" | "high"
    complexity: str                # "low" | "moderate" | "high"
    frequency_of_change: str       # "low" | "moderate" | "high"
    safety_critical: bool
    notes: str = ""                 # free-text reasoning, for human readers only - not used by the rules engine


@dataclass
class SDLCOption:
    name: str
    confidence: int              # 0-100


@dataclass
class SDLCRecommendation:
    factors: SDLCFactors
    ranked_options: list[SDLCOption]
    justification: str
    grounding_evidence: list[str] = field(default_factory=list)  # knowledge-base doc ids used
    approval_status: str = "pending"  # "pending" | "approved" | "rejected" | "auto-approved (non-interactive run)"
    approved_option: str = ""          # SDLC name the human actually approved, once decided


@dataclass
class ApprovalDecision:
    target_id: str          # requirement id, or "SDLC" for the SDLC recommendation
    decision: str             # "approved" | "rejected" | "modified" | "skipped" | "auto-approved (non-interactive run)"
    modified_value: str = ""  # new statement text (requirement) or chosen SDLC name, if applicable
    approver: str = ""         # who made this decision (or "system (auto-approved)" for non-interactive runs)
    timestamp: str = ""         # ISO-8601 timestamp of when the decision was made


@dataclass
class QualityCheckResult:
    requirement_id: str
    issues: list[str] = field(default_factory=list)  # e.g. ["ambiguity", "untestable"]
    status: str = "pass"                               # "pass" or "needs_clarification"


@dataclass
class ClarificationQuestion:
    requirement_id: str
    question: str


@dataclass
class ComplianceMapping:
    requirement_id: str
    applicable_standard: str        # knowledge-base doc id, or "none"
    required_control: str
    evidence: str
    gap: str                        # description of the gap, or "none"
    approval_checkpoint_needed: bool
    retention_obligation: str        # phrase, or "none"
