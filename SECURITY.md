# Security and privacy notes

This repository contains a student/demo prototype, not a production security boundary.

- The app has no authentication, authorization, or multi-user data isolation.
- Scenario and generated SRS text are sent to the selected Gemini or Anthropic provider when live LLM mode is used. No automatic PII masking is implemented.
- API keys belong in the local `.env` file. `.env` is excluded from Git; never commit a real key.
- Generated files under `output/` may contain scenario content and are excluded from Git by default.
- The knowledge base contains illustrative summaries, not authoritative legal, safety, or regulatory advice.

Before using real operational, customer, or regulated data, obtain the relevant organizational approvals and add appropriate privacy, access-control, retention, and audit controls.
