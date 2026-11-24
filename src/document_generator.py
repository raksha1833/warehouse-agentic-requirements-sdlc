"""
Documentation agent's rendering component (step 12): turns the pipeline's
structured result into a readable Software Requirements Specification and
a Requirements Traceability Matrix, both as Markdown files.

This intentionally does NOT call an LLM. By the time this runs, every piece
of data it needs already exists in the result dict produced by the earlier
agents - rendering data you already have doesn't need a fresh model call.
"""
import os
from datetime import date


class DocumentGenerator:
    def __init__(self, result: dict):
        self.result = result

    def _status_for(self, requirement_id: str) -> str:
        r = self.result
        req = next((req for req in r["requirements"] if req["id"] == requirement_id), None)
        status = req["approval_status"] if req else "pending"
        mapping = {
            "approved": "Approved",
            "modified": "Approved (Modified)",
            "rejected": "Rejected",
            "auto-approved (non-interactive run)": "Auto-approved (non-interactive run)",
            "pending": "Pending Human Review",
        }
        return mapping.get(status, "Pending Human Review")

    def generate_srs(self) -> str:
        r = self.result
        lines = [
            "# Software Requirements Specification",
            f"*Generated {date.today().isoformat()}*\n",
            "## 1. Scope",
            r["scenario"] + "\n",
            "## 2. Functional Requirements",
            "| ID | Statement | Confidence | Citation |",
            "|---|---|---|---|",
        ]
        for req in r["requirements"]:
            if req["category"] == "Functional":
                lines.append(f"| {req['id']} | {req['statement']} | {req['confidence']}% | {req['citation']} |")

        lines += [
            "",
            "## 3. Non-Functional Requirements",
            "| ID | Subtype | Statement | Confidence | Citation |",
            "|---|---|---|---|---|",
        ]
        for req in r["requirements"]:
            if req["category"] == "Non-Functional":
                lines.append(
                    f"| {req['id']} | {req['subtype']} | {req['statement']} | {req['confidence']}% | {req['citation']} |"
                )

        lines += ["", "## 4. Requirements Flagged for Review"]
        flagged_any = False
        for q in r["quality_check_results"]:
            if q["status"] == "needs_clarification":
                flagged_any = True
                lines.append(f"- **{q['requirement_id']}**: {', '.join(q['issues'])}")
        if not flagged_any:
            lines.append("- None. All requirements passed quality checks.")

        lines += ["", "## 5. Pending Clarification Questions"]
        if r["clarification_questions"]:
            for c in r["clarification_questions"]:
                lines.append(f"- **{c['requirement_id']}**: {c['question']}")
        else:
            lines.append("- None.")

        lines += [
            "",
            "## 6. Compliance Summary",
            "| Requirement | Applicable Standard | Required Control | Gap | Approval Checkpoint |",
            "|---|---|---|---|---|",
        ]
        for m in r["compliance_mappings"]:
            gate = "Yes" if m["approval_checkpoint_needed"] else "No"
            lines.append(
                f"| {m['requirement_id']} | {m['applicable_standard']} | {m['required_control']} | {m['gap']} | {gate} |"
            )

        sdlc = r["sdlc_recommendation"]
        lines += ["", "## 7. Recommended SDLC Model", "**Factors considered:**"]
        for k, v in sdlc["factors"].items():
            lines.append(f"- {k}: {v}")
        lines.append("\n**Ranked options:**")
        for opt in sdlc["ranked_options"]:
            lines.append(f"- {opt['name']}: {opt['confidence']}%")
        lines.append(f"\n**Justification:** {sdlc['justification']}")
        grounding = ", ".join(sdlc["grounding_evidence"]) if sdlc["grounding_evidence"] else "none"
        lines.append(f"\n**Grounded in:** {grounding}")
        lines.append(f"\n**Approval status:** {sdlc['approval_status']}")
        if sdlc["approved_option"]:
            lines.append(f"\n**Approved SDLC model:** {sdlc['approved_option']}")

        lines += ["", "## 8. Human Approval Record"]
        for d in r["approval_decisions"]:
            note = f" -> {d['modified_value']}" if d["modified_value"] else ""
            lines.append(f"- **{d['target_id']}**: {d['decision']}{note} (by {d['approver']} at {d['timestamp']})")

        if r.get("stakeholder_interview"):
            lines += ["", "## Appendix: Stakeholder Interview Transcript", r["stakeholder_interview"]]

        return "\n".join(lines)

    def generate_rtm(self) -> str:
        r = self.result
        lines = [
            "# Requirements Traceability Matrix",
            f"*Generated {date.today().isoformat()}*\n",
            "| Requirement ID | Statement | Source | Applicable Standard | Compliance Gap | Recommended SDLC | Status |",
            "|---|---|---|---|---|---|---|",
        ]

        top_sdlc = (
            r["sdlc_recommendation"]["approved_option"]
            or (
                r["sdlc_recommendation"]["ranked_options"][0]["name"]
                if r["sdlc_recommendation"]["ranked_options"]
                else "N/A"
            )
        )
        compliance_by_id = {m["requirement_id"]: m for m in r["compliance_mappings"]}
        source_label = (
            "Combined stakeholder interview (see SRS appendix)"
            if r.get("stakeholder_interview")
            else "Project scenario (see SRS section 1)"
        )

        for req in r["requirements"]:
            comp = compliance_by_id.get(req["id"], {})
            standard = comp.get("applicable_standard", "none")
            gap = comp.get("gap", "none")
            status = self._status_for(req["id"])
            # Note: source is the interview/scenario as a whole, not a specific
            # stakeholder's answer, since per-stakeholder attribution at the
            # individual-requirement level isn't implemented yet.
            lines.append(
                f"| {req['id']} | {req['statement']} | {source_label} | {standard} | {gap} | {top_sdlc} | {status} |"
            )

        return "\n".join(lines)

    def save(self, output_dir: str = "output") -> tuple[str, str]:
        os.makedirs(output_dir, exist_ok=True)
        srs_path = os.path.join(output_dir, "SRS.md")
        rtm_path = os.path.join(output_dir, "RTM.md")
        with open(srs_path, "w", encoding="utf-8") as f:
            f.write(self.generate_srs())
        with open(rtm_path, "w", encoding="utf-8") as f:
            f.write(self.generate_rtm())
        return srs_path, rtm_path
