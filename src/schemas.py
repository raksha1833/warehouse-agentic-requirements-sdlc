"""Shared data structures for IEEE 830 SRS generation and SDLC evaluation."""
from dataclasses import dataclass, field


@dataclass
class Requirement:
    id: str
    statement: str
    category: str
    subtype: str = ""
    citation: str = "none"
    confidence: int = 80
    needs_review: bool = False


@dataclass
class SRSResult:
    purpose: str = ""
    scope: str = ""
    definitions: list[str] = field(default_factory=list)
    references: list[str] = field(default_factory=list)
    product_perspective: str = ""
    product_functions: list[str] = field(default_factory=list)
    user_roles: list[dict] = field(default_factory=list)
    constraints: list[dict] = field(default_factory=list)
    assumptions_and_dependencies: list[str] = field(default_factory=list)
    apportioning_of_requirements: list[str] = field(default_factory=list)
    external_interfaces: dict = field(default_factory=dict)
    functional_requirements: list[dict] = field(default_factory=list)
    non_functional_requirements: list[dict] = field(default_factory=list)
    logical_database_requirements: list[str] = field(default_factory=list)
    design_constraints: list[str] = field(default_factory=list)
    appendices: list[str] = field(default_factory=list)
    missing_information: list[str] = field(default_factory=list)


@dataclass
class SDLCFactors:
    requirement_stability: str = "moderate"
    regulatory_criticality: str = "moderate"
    complexity: str = "moderate"
    frequency_of_change: str = "moderate"
    safety_critical: bool = False
    notes: str = ""


@dataclass
class SDLCOption:
    name: str
    confidence: int


@dataclass
class SDLCRecommendation:
    factors: SDLCFactors
    ranked_options: list[SDLCOption]
    justification: str
    phases: list[dict] = field(default_factory=list)
    advantages: list[str] = field(default_factory=list)
    disadvantages: list[dict] = field(default_factory=list)
    alternatives: list[dict] = field(default_factory=list)
    missing_information: list[str] = field(default_factory=list)
    grounding_evidence: list[str] = field(default_factory=list)
