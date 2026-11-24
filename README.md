# Agentic AI — Requirement Identification & SDLC Selection (Demo)

Two-agent pipeline for Evaluation 1:

1. **Requirement Identification Agent** — given a scenario/module description, lists functional and non-functional software requirements.
2. **SDLC Identification Agent** — given that requirements list, recommends a suitable SDLC model with justification.

Domain: manufacturing (smart warehouse/inventory tracking scenario).

## Project structure

```
warehouse-agentic-demo/
├── main.py                        # CLI entry point — run this
├── requirements.txt                # Python dependencies
├── .env.example                    # copy to .env and configure
├── output/                         # JSON result of each run is saved here
├── knowledge_base/
│   └── documents.json               # standards summaries + SDLC-selection guidance (see note below)
└── src/
    ├── config.py                   # reads settings from .env
    ├── schemas.py                  # dataclasses shared across agents
    ├── llm_client.py                # calls the LLM (real Anthropic API, or offline "mock")
    ├── retrieval.py                  # KnowledgeBase: TF-IDF retrieval, stands in for a vector DB
    ├── sdlc_rules.py                 # deterministic SDLC scoring engine (step 14) — no LLM
    ├── approval.py                    # human-in-the-loop approval gate (step 16)
    ├── document_generator.py         # renders the pipeline result into SRS.md and RTM.md
    ├── orchestrator.py              # Coordinator: runs the full agent pipeline + approval gate
    └── agents/
        ├── stakeholder_agent.py       # adaptive multi-role interview (Warehouse/Production/Architect/Quality)
        ├── requirement_agent.py     # Agent 1 — retrieval-grounded requirement extraction
        ├── quality_agent.py          # flags ambiguous/untestable/incomplete requirements
        ├── clarification_agent.py    # writes follow-up questions for flagged requirements
        ├── compliance_agent.py       # maps requirements to standards, flags gaps
        └── sdlc_agent.py             # Agent 2 — factor extraction + rules engine + justification

evaluation/
├── scenarios.py                       # 4 hand-authored scenarios with gold-standard requirement themes
└── evaluate.py                        # computes precision/recall/F1 and SDLC agreement (step 19)
```

## Retrieval-grounded generation (RAG)

Both agents now retrieve relevant knowledge-base entries *before* generating,
instead of answering purely from the LLM's general knowledge (this is step 6
of the design). `RequirementAgent` retrieves relevant `"standard"` entries
and asks the LLM to cite which one justifies each requirement, with a
confidence score; anything under 60% confidence gets flagged
`needs_review: true`. `SDLCAgent` does the same against `"sdlc_guidance"`
entries.

**Important note on the knowledge base:** `knowledge_base/documents.json`
contains original, plain-English *summaries* of general quality-management
concepts (traceability, records control, equipment calibration, etc.) written
for this prototype — **not** the actual ISO 9001 or RoHS standard text, which
is copyrighted and would need to be properly licensed for a real deployment.
This is flagged in the file's own `"disclaimer"` field so it's clear in your
report that these are illustrative stand-ins, not the licensed source.

**Retrieval method:** this uses TF-IDF + cosine similarity (via scikit-learn)
rather than a real embedding model, since that needs no downloaded model and
runs fully offline — a reasonable prototype-scale stand-in for the "vector
database for semantic retrieval" mentioned in step 18. Its limitation is
real and worth noting in your evaluation: TF-IDF only matches shared
*words*, not meaning, so a requirements list about "barcode scanning" won't
match SDLC guidance about "Agile" even when the recommendation is correct —
you'll see this happen in a default run (Agent 2's evidence list comes back
empty). Swapping in real sentence embeddings later (e.g.
`sentence-transformers` + a proper vector store) would fix that; nothing
outside `retrieval.py` would need to change to make that swap, since agents
only ever call `KnowledgeBase.retrieve(...)`.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env
```

By default `.env` has `LLM_PROVIDER=mock`, which runs the whole pipeline offline with
realistic canned output — useful for testing the code or demoing without needing an
API key or internet access.

To get **live** LLM-generated output for any scenario you type in, edit `.env`:

```
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...   # your own key from console.anthropic.com
```

(Any other LLM provider can be added the same way — see "Adding another provider" below.)

## Running it

```bash
# default scenario (warehouse inventory tracking)
python main.py

# your own scenario
python main.py --scenario "A manufacturing unit needs to schedule production runs across three machines based on incoming orders."

# force a specific provider for this run
python main.py --provider anthropic
```

Each run prints both agents' output to the terminal and saves the full result as JSON
to `output/demo_run.json` (or wherever `--out` points).

**Note on mock mode:** since it's canned data, mock mode always returns the same
warehouse-tracking example regardless of what scenario you pass in. Switch to
`LLM_PROVIDER=anthropic` to get output that actually responds to the scenario text.

## How this maps to the assignment

| Evaluation requirement | Where it's implemented |
|---|---|
| "At least two agents" | `RequirementAgent` and `SDLCAgent` |
| "Identify and list the software requirements for a given scenario" | `RequirementAgent.run()` |
| "Identify a suitable SDLC for the above specification" | `SDLCAgent.run()` — takes Agent 1's output as its input |
| Step 6: retrieval-grounded generation | `KnowledgeBase.retrieve()` called inside both agents before generation |
| Step 7: adaptive multi-stakeholder interview | `StakeholderInteractionAgent` — interviews 4 roles, asks follow-ups on vague answers |
| Step 10: adaptive follow-up on flagged requirements | `ClarificationAgent` — generates follow-up questions for anything the Quality Check agent flags |
| Step 10: requirement quality analysis | `QualityCheckAgent` — flags ambiguity, untestability, undefined terms, etc. |
| Step 11: compliance and security analysis | `ComplianceAgent` — maps requirements to standards, flags gaps, never makes a final legal call |
| Step 12: generate requirement artefacts | `DocumentGenerator` — renders `SRS.md` and `RTM.md` from the pipeline result |
| Step 14: deterministic SDLC selection engine | `sdlc_rules.score_sdlc_options()` — explicit rules, no LLM; see tests in `tests/test_sdlc_rules.py` |
| Step 16: human-in-the-loop controls | `ApprovalManager` — every requirement and the SDLC choice require an explicit human decision before being final |
| Step 17: platform security | `SECURITY.md` — honest mapping of what's actually implemented vs. genuinely missing |
| Step 19: test and evaluate the system | `evaluation/evaluate.py` — precision/recall/F1 and SDLC agreement across 4 scenarios |

## Evaluation (Phase 7)

`evaluation/evaluate.py` runs Agent 1 and Agent 2 directly (not the full
5-agent pipeline — see the file's docstring for exactly why) across 4
hand-authored manufacturing scenarios, each with a small gold-standard set
of requirement themes and a list of acceptable SDLC recommendations.
Requirement coverage is scored with TF-IDF cosine similarity rather than
exact string matching, since a correct requirement will rarely be worded
identically to the gold theme.

```bash
python -m evaluation.evaluate
```

**Latest run** (offline mock LLM, fully reproducible):

| Scenario | Requirements Produced | Precision | Recall | F1 | SDLC Recommended | Agreement |
|---|---|---|---|---|---|---|
| Smart warehouse / inventory tracking | 8 | 1.00 | 0.88 | 0.93 | Agile-DevSecOps hybrid | Yes |
| Production scheduling | 8 | 1.00 | 0.88 | 0.93 | Agile-DevSecOps hybrid | Yes |
| Supplier and vendor management | 8 | 1.00 | 1.00 | 1.00 | Agile-DevSecOps hybrid | No |
| Quality control and inspection tracking | 8 | 1.00 | 1.00 | 1.00 | Agile-DevSecOps hybrid | Yes |

**Average precision: 1.00, recall: 0.94, F1: 0.97, SDLC agreement: 0.75**

**Two things worth stating plainly about these numbers, not hiding:**

1. **The SDLC agreement rate isn't a real accuracy measurement in mock
   mode.** Only Agent 1's mock varies by scenario; the SDLC factor-extraction
   mock always returns the same generic "moderate" factors regardless of
   input, so every scenario gets the same "Agile-DevSecOps hybrid"
   recommendation. It happens to fall outside the supplier scenario's
   acceptable list, producing the one "No." This reflects a limitation of
   the offline test fixture, not the system reasoning badly — a live API
   key would let this actually vary per scenario and make the metric meaningful.
2. **The two "missed" performance themes are a measurement artifact, not a
   real gap.** Both scenarios did produce a concrete timing requirement
   (e.g. "within 2 seconds," "within 10 seconds") — TF-IDF just doesn't
   recognize that as similar to the gold theme's phrasing ("short time
   performance"), so it scored just under the match threshold (0.138 and
   0.05). Worth naming in a report: the evaluation methodology itself has
   limits, separate from whatever the system being evaluated does.

## How Agent 2 works now (Phase 4)

Earlier, one LLM call both invented the SDLC ranking and explained it — meaning
the ranking was only as trustworthy as "the LLM said so." It's now split
into three steps so the ranking is auditable:

1. **LLM extracts structured factors** from the requirements (stability,
   regulatory criticality, complexity, frequency of change, safety-critical
   or not) — a language-understanding task, so an LLM call still makes sense.
2. **`sdlc_rules.score_sdlc_options()` computes the ranking** — a plain
   Python function with explicit rules (e.g. "safety-critical -> V-Model
   gets +45"), no LLM involved. Given the same factors, it always returns
   the same ranking — see `tests/test_sdlc_rules.py`.
3. **LLM only explains** the already-decided ranking in plain language. It's
   told the ranking is fixed, not a decision it's making.

Run the tests with `python -m unittest discover -s tests`.

## Human approval (Phase 5)

Nothing is treated as final until a human acts on it (step 16). After the
SDLC recommendation is produced, `python main.py` walks you through:

- **Each requirement**: `[a]pprove`, `[r]eject`, `[m]odify` (type a replacement
  statement), or `[s]kip` (leave pending).
- **The SDLC recommendation**: press Enter to approve the top-ranked option,
  type a number to pick a different ranked option instead, or `r` to reject.

Every decision is recorded in `approval_decisions` (and in `SRS.md`'s "Human
Approval Record" section) — including *who* made it, *when*, and *when
nobody actually reviewed it*. On the first prompt in an interactive
session, you'll be asked for your name once; it's reused for every decision
in that run. Run with `--auto-approve` to skip the prompts (useful for
testing, or CI): this still records a decision for every item, but tagged
`"auto-approved (non-interactive run)"` with approver `"system
(auto-approved)"`, so the audit trail never claims a person looked at
something they didn't.

```bash
python main.py                  # interactive approval
python main.py --auto-approve    # skip prompts, tag everything as auto-approved
```

The RTM's Status column and the SRS's requirement tables now reflect the
*actual* decision (Approved / Approved (Modified) / Rejected / Pending),
not just a heuristic guess about whether something looked risky.

## Multi-stakeholder interview (Revision 1)

`python main.py` (no flags) now runs a **Stakeholder Interaction Agent**
before anything else — an adaptive interview across four roles (Warehouse
Worker, Production Planner, Software Architect/Developer,
Quality/Compliance Officer), covering two related services (warehouse
inventory management + production scheduling) instead of one isolated
scenario. Their combined transcript becomes the "scenario" text fed into
the rest of the pipeline below, so the requirement set naturally spans more
than one stakeholder's concerns — including a genuine cross-module
integration requirement ("check warehouse stock before confirming a
production schedule") that only makes sense because two services were
combined.

If an answer looks vague or incomplete, one follow-up question is asked
before moving on — in mock mode this never actually fires (the mock always
judges answers as sufficient; see `stakeholder_agent.py`'s docstring), but
it does with a real Anthropic API key.

Three ways to run it:
```bash
python main.py                  # full interview, interactive
python main.py --auto-approve    # full interview, non-interactive (canned answers + auto-approval)
python main.py --quick           # skip the interview entirely, original single-paragraph scenario
python main.py --scenario "..."   # skip the interview, use this text directly
```

**Mock system upgrade, worth noting:** the Quality Check, Clarification,
and Compliance agents' offline mocks used to be tied to one fixed 8-item
requirement list — they'd have shown mismatched flavor text against any
other scenario. They're now dynamic: they parse whatever requirement IDs
and retrieval evidence they're actually given and generate a plausible
response for exactly those items. This is what makes the 12-requirement
combined scenario work correctly end to end in mock mode, and it resolves
a limitation flagged earlier in this project's own report.

## Full pipeline

```
scenario (built from the stakeholder interview, or given directly)
   │
   ▼
RequirementAgent  ──uses──> KnowledgeBase (standards)
   │  (requirements)
   ▼
QualityCheckAgent
   │  (pass / needs_clarification + issues)
   ▼
ClarificationAgent  (only runs on flagged requirements)
   │  (follow-up questions)
   ▼
ComplianceAgent  ──uses──> KnowledgeBase (standards, per-requirement retrieval)
   │  (standard mappings, gaps, approval flags)
   ▼
SDLCAgent  ──uses──> KnowledgeBase (SDLC guidance)
   │  (ranked SDLC recommendation)
   ▼
ApprovalManager  (every requirement + the SDLC choice need a human decision)
   ▼
final result (output/demo_run.json, SRS.md, RTM.md)
```

Clarification questions and compliance gaps are surfaced, not auto-resolved —
a human reviews and answers/approves these before anything is considered final.

## Generated documents (Phase 3)

Every run also writes two Markdown documents to the output folder, built
straight from the pipeline's own data (no extra LLM call needed, since the
data already exists by this point):

- **`SRS.md`** — a readable Software Requirements Specification: scope,
  functional/non-functional requirements with confidence and citations,
  what got flagged for review, pending clarification questions, the
  compliance summary, and the SDLC recommendation.
- **`RTM.md`** — a Requirements Traceability Matrix: one row per
  requirement, linking it to its source, the standard it maps to, any
  compliance gap, the recommended SDLC, and whether it's ready to baseline
  or still pending human review.

**Known limitation worth noting in your report:** the RTM's "Source" column
now names the combined stakeholder interview when one was run, but still
doesn't attribute an individual requirement to the *specific* stakeholder
who raised it — every requirement from a run points to the same interview
transcript as a whole. A full system would trace each requirement to the
exact answer that produced it; that finer-grained attribution isn't
implemented yet.

The `Orchestrator` class is a stand-in for the full **Coordinator agent** described in the
project's multi-agent architecture. It runs the requirement/quality/clarification/compliance/
SDLC pipeline in sequence, with the stakeholder interview and human approval as separate
steps around it in `main.py`.

## Adding another provider

`LLMClient._call_anthropic` is the only method that talks to a specific API. To add
OpenAI, Gemini, or a self-hosted model, add a new method (e.g. `_call_openai`) following
the same shape — take `(system_prompt, user_prompt)`, return the raw text response — and
add a branch for it in `complete()`. Neither agent needs to change, since they only ever
call `self.llm.complete(...)`.
