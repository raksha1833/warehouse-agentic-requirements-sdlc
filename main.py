"""
Entry point for the evaluation demo.

By default, this runs a full multi-stakeholder interview (Warehouse Worker,
Production Planner, Software Architect/Developer, Quality/Compliance
Officer) to build a combined scenario spanning warehouse inventory
management AND production scheduling - two related services, so the
requirement set naturally spans more than one stakeholder's concerns.

That combined transcript then flows through the same pipeline as before:
  Agent 1 identifies requirements, grounded in retrieved standards.
  Quality Check / Clarification agents flag and follow up on vague items.
  Compliance agent maps requirements to standards and flags gaps.
  Agent 2 recommends a suitable SDLC, grounded in retrieved guidance.
  A human approves, rejects, or modifies every requirement and the SDLC choice.

Usage:
    python main.py                          # full interview, interactive
    python main.py --auto-approve            # full interview, non-interactive (canned answers + auto approval)
    python main.py --quick                   # skip the interview, use the original single-paragraph scenario
    python main.py --scenario "Custom text"   # skip the interview, use this scenario text directly
    python main.py --provider anthropic       # use the real Anthropic API instead of the offline mock
"""
import argparse
import json
import os

from src.agents.stakeholder_agent import StakeholderInteractionAgent
from src.document_generator import DocumentGenerator
from src.llm_client import LLMClient
from src.orchestrator import Orchestrator

DEFAULT_SCENARIO = (
    "A manufacturing unit wants a system to track raw material and finished "
    "goods inventory in its warehouse, using barcode scanning, with alerts "
    "when stock runs low."
)


def main():
    parser = argparse.ArgumentParser(description="Run the agentic requirement-gathering and SDLC-identification pipeline.")
    parser.add_argument("--scenario", default=None, help="Skip the interview and use this scenario text directly")
    parser.add_argument("--quick", action="store_true", help="Skip the interview and use the original single-paragraph warehouse scenario")
    parser.add_argument("--provider", default=None, help="LLM provider: 'anthropic' or 'mock' (overrides .env)")
    parser.add_argument("--out", default="output/demo_run.json", help="Where to save the JSON result")
    parser.add_argument(
        "--auto-approve",
        action="store_true",
        help="Non-interactive mode: auto-fills the stakeholder interview with canned answers and auto-approves everything, tagged as such in the record",
    )
    args = parser.parse_args()

    interview_transcript = None
    if args.scenario:
        scenario = args.scenario
    elif args.quick:
        scenario = DEFAULT_SCENARIO
    else:
        interview_transcript = StakeholderInteractionAgent(LLMClient(provider=args.provider)).run(
            interactive=not args.auto_approve
        )
        scenario = (
            "Combined stakeholder interview for a warehouse & inventory management module "
            "integrated with a production scheduling module:\n\n" + interview_transcript
        )

    orchestrator = Orchestrator(provider=args.provider, interactive_approval=not args.auto_approve)
    result = orchestrator.run(scenario)
    if interview_transcript is not None:
        result["stakeholder_interview"] = interview_transcript

    print("\n=== SCENARIO ===")
    print(result["scenario"])

    print("\n=== RETRIEVED EVIDENCE (standards, for Agent 1) ===")
    if result["requirement_evidence_used"]:
        for e in result["requirement_evidence_used"]:
            print(f"  [{e['id']}] {e['title']} (score: {e['relevance_score']})")
    else:
        print("  (no standards matched this scenario above the relevance threshold)")

    print("\n=== AGENT 1: IDENTIFIED REQUIREMENTS ===")
    for r in result["requirements"]:
        tag = r["category"] + (f"/{r['subtype']}" if r["subtype"] else "")
        flag = "  <-- NEEDS HUMAN REVIEW" if r["needs_review"] else ""
        print(f"  {r['id']} [{tag}] (citation: {r['citation']}, confidence: {r['confidence']}%): {r['statement']}{flag}")

    print("\n=== QUALITY CHECK ===")
    for q in result["quality_check_results"]:
        status = "OK" if q["status"] == "pass" else f"FLAGGED ({', '.join(q['issues'])})"
        print(f"  {q['requirement_id']}: {status}")

    print("\n=== CLARIFICATION QUESTIONS ===")
    if result["clarification_questions"]:
        for c in result["clarification_questions"]:
            print(f"  [{c['requirement_id']}] {c['question']}")
    else:
        print("  (none needed - all requirements passed quality checks)")

    print("\n=== COMPLIANCE MAPPINGS ===")
    for m in result["compliance_mappings"]:
        gate = "  [APPROVAL CHECKPOINT NEEDED]" if m["approval_checkpoint_needed"] else ""
        print(f"  {m['requirement_id']} -> standard: {m['applicable_standard']}, gap: {m['gap']}{gate}")

    print("\n=== RETRIEVED EVIDENCE (SDLC guidance, for Agent 2) ===")
    if result["sdlc_evidence_used"]:
        for e in result["sdlc_evidence_used"]:
            print(f"  [{e['id']}] {e['title']} (score: {e['relevance_score']})")
    else:
        print("  (no guidance matched these requirements above the relevance threshold)")

    print("\n=== AGENT 2: SDLC RECOMMENDATION ===")
    print("Factors considered:")
    for k, v in result["sdlc_recommendation"]["factors"].items():
        print(f"  - {k}: {v}")
    print("Ranked options:")
    for opt in result["sdlc_recommendation"]["ranked_options"]:
        print(f"  - {opt['name']}: {opt['confidence']}%")
    print(f"Justification: {result['sdlc_recommendation']['justification']}")
    print(f"Grounded in: {result['sdlc_recommendation']['grounding_evidence']}")

    print("\n=== HUMAN APPROVAL RECORD ===")
    for d in result["approval_decisions"]:
        note = f" -> {d['modified_value']}" if d["modified_value"] else ""
        print(f"  {d['target_id']}: {d['decision']}{note} (by {d['approver']} at {d['timestamp']})")

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w") as f:
        json.dump(result, f, indent=2)
    print(f"\nFull result saved to {args.out}")

    srs_path, rtm_path = DocumentGenerator(result).save(output_dir=os.path.dirname(args.out) or "output")
    print(f"SRS document saved to {srs_path}")
    print(f"Traceability matrix saved to {rtm_path}")


if __name__ == "__main__":
    main()
