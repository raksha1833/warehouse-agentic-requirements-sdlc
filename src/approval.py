"""
Human-in-the-loop approval (step 16): nothing an agent produces is treated
as final until a human explicitly accepts, rejects, or modifies it.

This is a minimal CLI implementation of that control - a real system would
do this through a proper web UI with real authentication, but the
underlying requirement (a human must act before anything is baselined)
doesn't change.

Every decision records who made it and when (the audit-trail fix from
SECURITY.md) - including when nobody actually reviewed it, so the record
never falsely implies a human looked at something in a non-interactive run.

A non-interactive mode is included for automated/CI runs (and for
generating demo output without blocking on stdin) - it still records a
decision for every item, but tagged as "auto-approved (non-interactive
run)" with approver "system (auto-approved)", rather than a real person.
"""
from dataclasses import replace
from datetime import datetime

from .schemas import ApprovalDecision, Requirement, SDLCRecommendation

AUTO_TAG = "auto-approved (non-interactive run)"
SYSTEM_APPROVER = "system (auto-approved)"


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class ApprovalManager:
    def __init__(self, interactive: bool = True, approver: str | None = None):
        self.interactive = interactive
        self._approver = approver  # cached after first prompt, so we only ask once per session

    def _get_approver(self) -> str:
        if not self.interactive:
            return SYSTEM_APPROVER
        if self._approver:
            return self._approver
        entered = input("Enter your name for the approval record: ").strip()
        self._approver = entered or "unspecified approver"
        return self._approver

    def review_requirements(
        self, requirements: list[Requirement]
    ) -> tuple[list[Requirement], list[ApprovalDecision]]:
        if not self.interactive:
            decided = [replace(r, approval_status=AUTO_TAG) for r in requirements]
            decisions = [
                ApprovalDecision(target_id=r.id, decision=AUTO_TAG, approver=SYSTEM_APPROVER, timestamp=_now())
                for r in requirements
            ]
            return decided, decisions

        approver = self._get_approver()
        print("\n--- HUMAN APPROVAL: REQUIREMENTS ---")
        print("For each requirement: [a]pprove, [r]eject, [m]odify, or [s]kip (leave pending)\n")

        decided, decisions = [], []
        for r in requirements:
            flag = "  (flagged for review)" if r.needs_review else ""
            print(f"{r.id}{flag}: {r.statement}")
            choice = input("  decision [a/r/m/s]: ").strip().lower()
            ts = _now()

            if choice == "a":
                decided.append(replace(r, approval_status="approved"))
                decisions.append(ApprovalDecision(target_id=r.id, decision="approved", approver=approver, timestamp=ts))
            elif choice == "r":
                decided.append(replace(r, approval_status="rejected"))
                decisions.append(ApprovalDecision(target_id=r.id, decision="rejected", approver=approver, timestamp=ts))
            elif choice == "m":
                new_text = input("  new statement: ").strip()
                decided.append(replace(r, statement=new_text or r.statement, approval_status="modified"))
                decisions.append(
                    ApprovalDecision(
                        target_id=r.id, decision="modified", modified_value=new_text, approver=approver, timestamp=ts
                    )
                )
            else:
                decided.append(replace(r, approval_status="pending"))
                decisions.append(ApprovalDecision(target_id=r.id, decision="skipped", approver=approver, timestamp=ts))
        return decided, decisions

    def review_sdlc(self, recommendation: SDLCRecommendation) -> tuple[SDLCRecommendation, ApprovalDecision]:
        top_name = recommendation.ranked_options[0].name if recommendation.ranked_options else ""

        if not self.interactive:
            recommendation.approval_status = AUTO_TAG
            recommendation.approved_option = top_name
            decision = ApprovalDecision(
                target_id="SDLC", decision=AUTO_TAG, modified_value=top_name, approver=SYSTEM_APPROVER, timestamp=_now()
            )
            return recommendation, decision

        approver = self._get_approver()
        print("\n--- HUMAN APPROVAL: SDLC RECOMMENDATION ---")
        for i, opt in enumerate(recommendation.ranked_options, start=1):
            print(f"  {i}. {opt.name} ({opt.confidence}%)")
        print(f"Justification: {recommendation.justification}\n")

        choice = input("Press Enter to approve the top option, type a number to pick another, or 'r' to reject: ")
        choice = choice.strip().lower()
        ts = _now()

        if choice == "r":
            recommendation.approval_status = "rejected"
            recommendation.approved_option = ""
            decision = ApprovalDecision(target_id="SDLC", decision="rejected", approver=approver, timestamp=ts)
        elif choice.isdigit() and 1 <= int(choice) <= len(recommendation.ranked_options):
            chosen = recommendation.ranked_options[int(choice) - 1].name
            recommendation.approval_status = "approved"
            recommendation.approved_option = chosen
            decision = ApprovalDecision(
                target_id="SDLC", decision="approved", modified_value=chosen, approver=approver, timestamp=ts
            )
        else:
            recommendation.approval_status = "approved"
            recommendation.approved_option = top_name
            decision = ApprovalDecision(
                target_id="SDLC", decision="approved", modified_value=top_name, approver=approver, timestamp=ts
            )

        return recommendation, decision
