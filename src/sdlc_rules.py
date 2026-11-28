"""
Deterministic SDLC scoring engine (step 14).

Converts structured project factors into a ranked list of SDLC options
using explicit rules, mirroring the project-condition table from the
design doc. This is intentionally NOT an LLM call: the ranking needs to be
auditable — you can point at the exact rule that fired, rather than trusting
an LLM's holistic judgment call. SDLCAgent combines this ranking with
retrieved methodology profiles to produce the structured explanation.
"""
from .schemas import SDLCFactors, SDLCOption

_CANDIDATES = ["Agile Scrum", "Incremental/Iterative", "Waterfall", "V-Model", "Spiral", "Agile-DevSecOps Hybrid"]


def score_sdlc_options(factors: SDLCFactors) -> list[SDLCOption]:
    scores = {name: 0 for name in _CANDIDATES}

    # Stable requirements with extensive approvals -> Waterfall
    if factors.requirement_stability == "stable":
        scores["Waterfall"] += 40
        scores["Agile Scrum"] -= 15

    # Safety-critical / strict verification needs -> V-Model
    if factors.safety_critical:
        scores["V-Model"] += 45
        scores["Agile Scrum"] -= 10
        scores["Waterfall"] += 10

    # High complexity / technical uncertainty -> Spiral
    if factors.complexity == "high":
        scores["Spiral"] += 30

    # Frequently changing requirements -> Agile
    if factors.frequency_of_change == "high":
        scores["Agile Scrum"] += 40
        scores["Waterfall"] -= 20

    # High regulation with continued delivery needs -> DevSecOps / hybrid
    if factors.regulatory_criticality == "high" and factors.frequency_of_change != "low":
        scores["Agile-DevSecOps Hybrid"] += 35

    # High or moderate regulation with evolving requirements -> hybrid
    if factors.regulatory_criticality in ("moderate", "high") and factors.requirement_stability != "stable":
        scores["Agile-DevSecOps Hybrid"] += 25

    # Baseline lean toward Agile for ordinary, non-safety-critical, non-high-complexity work
    if not factors.safety_critical and factors.complexity != "high":
        scores["Agile Scrum"] += 15

    positive = {name: max(0, s) for name, s in scores.items()}
    top = max(positive.values()) if positive else 0
    if top <= 0:
        return [SDLCOption(name="Agile", confidence=50)]

    ranked = sorted(positive.items(), key=lambda kv: kv[1], reverse=True)
    options = [
        SDLCOption(name=name, confidence=min(95, round(raw / top * 90) + 5))
        for name, raw in ranked
        if raw > 0
    ]
    return options[:3]
