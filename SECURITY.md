# Security & Platform Controls (Step 17)

This maps the design spec's 12 platform-security controls against what this
prototype *actually* does — split honestly into what's real, what's partial,
and what's a genuine gap. A course-project prototype isn't expected to
implement all of this; what matters is knowing exactly which of these are
handled, and being able to say precisely what's missing and why.

## Already true, mostly incidentally

- **Retrieval-source allowlisting** — `KnowledgeBase` only ever loads from
  the local `knowledge_base/documents.json` file. There is no code path
  that lets retrieval reach the open internet, so this control exists by
  construction, not because of explicit access-control logic.
- **Agent-level least privilege (informal)** — each agent class only
  receives the data/tools it actually needs. `ClarificationAgent` never
  receives the knowledge base at all; `ComplianceAgent` never sees SDLC
  guidance; `SDLCAgent` never sees anything beyond the requirements text.
  This isn't enforced by a formal permission system — it's just how the
  classes were built — but it's a real property of the code, not aspirational.
- **Encryption in transit (partial)** — calls to the real Anthropic API
  (`LLM_PROVIDER=anthropic`) go over HTTPS via the official SDK. This is
  inherited for free from the SDK, not something this project implemented.
- **Knowledge-base versioning (partial)** — every entry in `documents.json`
  carries a `version` and `effective_date`, per step 5. Nothing currently
  checks that version at retrieval time, and the LLM model version used for
  a given run isn't recorded in the output — a real, cheap-to-fix gap.

## Genuine gaps — not implemented

- **Role-based access control** — no user accounts or roles exist; anyone
  running the script can approve anything.
- **Multi-factor authentication** — not applicable to a single-user CLI
  tool, but would be required the moment this became a real multi-user system.
- **Encryption at rest** — `knowledge_base/documents.json` and everything
  in `output/` sit on disk as plain text.
- **Sensitive-data masking** — scenario/requirements text is sent to the
  LLM exactly as typed. If this were fed by real stakeholder interviews
  (step 3) containing names, contact details, or proprietary process
  details, none of that gets stripped or masked first.
- **Secure prompt and output filtering** — nothing inspects incoming text
  for prompt-injection attempts before it reaches the LLM. This matters
  specifically because step 3's input sources include raw emails and
  documents, which could contain adversarial text, intentionally or not.
- **Session isolation** — not applicable to a single-user CLI run.
- **Data-retention policy** — output files accumulate in `output/`
  indefinitely; nothing expires or deletes old runs.

## Partially implemented, with a specific fix identified

- **Audit logging** — ~~`ApprovalDecision` doesn't record who approved
  something or when~~ **Fixed**: every `ApprovalDecision` now records an
  `approver` and a `timestamp` (see `src/approval.py`). Interactive runs
  prompt for a name once per session; non-interactive runs are tagged
  `"system (auto-approved)"` so the record never falsely implies a human
  reviewed something they didn't. What's still missing for a real
  deployment: this isn't tamper-evident (a plain JSON/Markdown file can be
  edited after the fact) and there's no real authentication behind the
  approver name — anyone can type any name at the prompt.

## If this were prioritized for a real deployment

Roughly in order of value for effort: **(1)** sensitive-data masking before
anything reaches the LLM, since manufacturing input sources (supplier
contracts, worker data) are genuinely sensitive; **(2)** ~~timestamp +
approver identity on every `ApprovalDecision`~~ done; **(3)** tamper-evident
audit storage (e.g. append-only log or hash-chaining) so the approval
record itself can't be silently edited; **(4)** RBAC, once this moves
beyond a single-user CLI tool.
