# Security and privacy notes

This repository contains a student/demo prototype, not a production security boundary.

- The app has no authentication, authorization, or multi-user data isolation.
- Before prompts are sent to Gemini or Anthropic, a local pattern-based privacy guard classifies and masks common identifiers, including labelled patient IDs, labelled names and dates of birth, email addresses, phone numbers, government IDs, and payment-card numbers. Structured SRS fields with sensitive labels are also masked.
- The privacy guard does not retain the original matched values. A redaction summary reports category counts only.
- Pattern-based detection cannot guarantee recognition of unlabelled names or every jurisdiction-specific identifier. Review inputs before use and do not treat the guard as a substitute for organizational privacy controls.
- API keys belong in the local `.env` file. `.env` is excluded from Git; never commit a real key.
- Generated files under `output/` contain the masked scenario/SRS content and are excluded from Git by default.
- The knowledge base contains illustrative summaries, not authoritative legal, safety, or regulatory advice.

Before using real operational, customer, or regulated data, obtain the relevant organizational approvals and add appropriate privacy, access-control, retention, and audit controls.
